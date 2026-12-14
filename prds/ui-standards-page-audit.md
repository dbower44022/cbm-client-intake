# UI standards page audit

Last Updated: 12-13-26 15:10 · Revision 0.36 — change log at the end.

Every page and pop-up of the cbm-client-intake applications, checked against `UI-STANDARDS.md` revision 0.25 (UI-1 to UI-36). Phase 6 of `prds/ui-standards-build-plan.md` builds from this audit. The prompt is `prompts/ui-standards-page-audit-prompt.md`, revision 0.2.

**How to read it.** The pages are grouped under their applications. Each line gives the rule, what is wrong in the member's words, where it is, and what the rule wants. "Inferred from the code" means the line was read from the code and not yet seen on screen. The rendered half removes that mark from each line it confirms, strikes each line the screen disproves, and adds what only the screen shows.

**What is not repeated here.** The failures already in `prds/ui-standards-phase6-findings.md` (My Mentor Profile, Ambassador Activity, the footer's missing space) and its ruling on My Mentor Profile's two colour-coded checkboxes. Choices already made in `prds/ui-standards-build-choices.md` count as passes. A deferral there, such as choice 7 (status lines) or choice 26 (date formats), is still listed, so phase 6 knows the work.

**Status.** Code half done: 1232 lines under the applications and 74 under Shared pieces, all inferred from the code. Rendered half: done for every sign-in and the public pages — 140 lines confirmed on screen, 4 struck, 98 added. Pages switched off on the local copy, or needing a save, a link or a submission, are marked "Not checked" with the reason.

## The home page (`/`)

### The page as a whole, signed in

- UI-18: A message from a button on the home page is written into one red line at the foot of the main column, below every panel, where a member will not see it. This covers the refusal to hide Chapter News, a text size or panel choice that was not saved, a news Dismiss or "I have read this" that failed, and a digest choice that was not saved. The line has `role="status"` and the class `home2__msg`, so the bridge (choice 5) does not catch it. The rule wants a message pop-up. (inferred from the code: portal/frontend/home.js:993, home.js:1079, home.js:371, home.js:836, home.js:926, home.js:1008)
- UI-8: The Hide button on Chapter News stays visible and active, which is right. But its "can't be hidden" message goes to that same unseen line, not to a pop-up, so the press seems to do nothing. (inferred from the code: portal/frontend/home.js:370)
- UI-32: The greeting's date is formatted by hand with the browser's `toLocaleDateString`, as "Wednesday, December 9". The rule wants the shared formatter (`CBMFormat`) and the member's date format. Deferred by choice 26. (seen on screen; code: portal/frontend/home.js:65)
- UI-34: The home page's own drop-down menus (Directories, Marketing, More and the menu under the member's name) open with a click and close with Escape, but the arrow keys do not move through them. The header's arrow-key handling works only for the header's own menu, and the home page keeps its own bar (choice 14). The rule wants arrow keys in every menu. (seen on screen; code: portal/frontend/home.js:103, frontend/shared/header.js:144)
- UI-30: My Settings in the menu under the member's name replaces the home page in the home tab, because the shared menu goes there with `location.href`. Before the shared menu, the home page opened My settings in its own named tab. The rule wants the home page to stay open and each application to open in its own tab. (inferred from the code: frontend/shared/header.js:181, portal/frontend/home.js:305)
- UI-27: The Reminders panel's link reads "Training center", and the menu under the member's name read "Training center" before the shared menu replaced it. Help calls it "Training Center". The rule wants one name per thing. (seen on screen; code: portal/frontend/home.js:329, frontend/shared/header.js:221)
- UI-34: Several small labels are below 13 pixels: the statistic labels and the "Where you're needed" heading (12 px), the co-mentor tag (12 px), and the count badge on an application in the bar (11 px). The rule wants nothing under 13 pixels at Standard size. (inferred from the code: portal/frontend/home.css:60, home.css:244, home.css:251, home.css:283, home.css:306)
- UI-35: At about 1,000 pixels the right-hand column keeps half the width, so the main column is cramped: a course reminder wraps over three lines and the My clients headings wrap. At 700 pixels the columns stack, which passes. (seen on screen)

### Today panel

- UI-29: When the read fails, the panel shows "Your clients and sessions could not be read: " followed by the server's raw words, such as "the server answered 500", and "Reload the page to try again". The rule wants "This panel could not load." with a Try again button, and no technical detail. (inferred from the code: portal/frontend/home.js:590)
- UI-32: Session times and "Coming up" days are formatted by hand with `toLocaleTimeString` and `toLocaleDateString`. Deferred by choice 26. (inferred from the code: portal/frontend/home.js:428, home.js:509)
- UI-16: "Coming up" runs every later session this week into one line, separated by middle dots ("Coming up: Thu 2:00 PM Riverside Bakery · Fri 10:00 AM …"). With three or more sessions this is the run-on list the rule forbids; it wants one per line. (inferred from the code: portal/frontend/home.js:504)

### My clients panel

- UI-29: The same raw failure line as Today ("could not be read: the server answered …"), with no Try again button. (inferred from the code: portal/frontend/home.js:590)
- UI-32: Last contact and Next session are formatted by hand ("Dec 9", "Wed, Dec 9, 2:30 PM"), without the year the default format carries. Deferred by choice 26. (seen on screen; code: portal/frontend/home.js:429, home.js:432)
- Pass, in doubt: the grid uses the shared grid with a memory key, and its client names are real links to the record, which opens in its own tab as UI-30 wants for an engagement.
- UI-22 and UI-32: The grid's count reads "6 rows". The rule wants the count with its noun, "6 clients". (seen on screen)

### Reminders panel

- UI-29: A failed read shows "Your reminders could not be read: " with the raw server words, and no Try again button. (inferred from the code: portal/frontend/home.js:737)
- UI-29: When part of the list could not be read, the panel says so in a line but offers no Try again button, only "Reload the page". (inferred from the code: portal/frontend/home.js:710)
- UI-32: The session dates inside a reminder ("A session (Dec 9): no notes yet", "still marked Scheduled") are formatted by hand on the server with `strftime("%b %-d")`, which drops the year. The rule wants the one shared format, `Dec 9, 2026` by default. (seen on screen; code: portal/needs.py:193, portal/needs.py:232)
- UI-27: A reminder reads "A session (Dec 9): still marked Scheduled". It is a fragment, not a sentence, and "Scheduled" is the CRM's status word. The rule wants complete, plain sentences. (seen on screen; code: portal/needs.py:237)
- UI-32 and UI-27: An overdue-session reminder starts with the raw date and repeats the client's name under its own name: "2026-11-21 - Ashgrove Cabinetry (Nov 21): still marked Scheduled". The rule wants one date in the member's format, in a plain sentence, such as "The session on Nov 21, 2026 is still marked as scheduled." (seen on screen)

### At the chapter panel

- UI-29: A failed read shows "The chapter's numbers could not be read: " with the raw server words and no Try again button. A part failure says "Part of this panel could not be read. Reload the page to try again." with no button either. (inferred from the code: portal/frontend/home.js:797, home.js:777)
- UI-32: Numbers are formatted with the browser's `toLocaleString`, not the shared formatter. Deferred by choice 26. (inferred from the code: portal/frontend/home.js:748)

### Chapter News panel

- UI-29: A failed read shows "The news could not be read: " with the raw server words; Past news shows "Past news could not be read: … Try again in a moment." Neither offers a Try again button. (inferred from the code: portal/frontend/home.js:943, home.js:871)
- UI-18: A failed Dismiss or "I have read this" goes to the unseen line at the page foot (see the page as a whole). (inferred from the code: portal/frontend/home.js:836)
- ~~UI-20: The Past news button has its side padding removed, so it reads as navy text in a line, not as a button. The rule wants every button recognisable as a button, with a fill and padding. (inferred from the code: portal/frontend/home.css:333)~~ Struck: wrong; the screen shows a pale navy fill, padding and 32 pixels height.
- UI-18: The weekly digest tick box saves on a click; a failed save goes to the unseen line at the page foot. (inferred from the code: portal/frontend/home.js:926)

### Upcoming events panel (the events rail, moved in)

- UI-10: Register and Cancel ask "Register for … on Tue 14 Oct?" with Yes and No drawn in the row itself, in place of the button. The rule wants every action and every confirmation in a pop-up. (inferred from the code: portal/frontend/app.js:253)
- UI-18: The inline confirmation's buttons are a bare "Yes" and "No". The rule wants buttons named by what they do, such as *Register* and *Keep my place*, with Cancel rightmost in grey. (inferred from the code: portal/frontend/app.js:257)
- UI-9: Cancel on a registered event, the No of the confirmation, and "Show them" after hiding every event are buttons styled as underlined blue links. The rule wants every action to look like a button. (inferred from the code: portal/frontend/app.js:258, app.js:324, app.js:343, portal/frontend/styles.css:321)
- UI-18: A refused registration or cancellation is written as red text under the row (`portal__rowmsg`). That class names no error and has no alert role, so the bridge does not catch it. The rule wants a message pop-up. (inferred from the code: portal/frontend/app.js:242, app.js:275, app.js:290)
- UI-18: "Your choice was not saved." after ticking a filter box is written into the rail with `role="status"`; the bridge does not catch it. (inferred from the code: portal/frontend/app.js:402, portal/frontend/index.html:53)
- UI-29: "The events calendar is unavailable right now." with no Try again button. (inferred from the code: portal/frontend/app.js:444)
- UI-32: The row date is built by hand as "Tue 14 Oct", day before month, from the payload's parts and `toLocaleDateString`. The rule wants the shared format, `Tue, Oct 14, 2026`, with the weekday first on events, and a time zone on events. (inferred from the code: portal/frontend/app.js:203, app.js:210)
- UI-20: The "3 more events later" fold button has no fill: a transparent box with a dashed border and blue text. The rule wants a fill that stands out from the panel. (inferred from the code: portal/frontend/styles.css:343)
- Not checked on screen: the panel did not appear for Joe Mentor on the local copy. The lines above stay inferred from the code.

### Analytics panel (moved in)

- UI-29: A panel that fails to draw says "Could not render this panel." with no Try again button. (inferred from the code: portal/frontend/app.js:478)
- UI-32: "as of" times are formatted by hand with `toLocaleString`. Deferred by choice 26. (seen on screen; code: portal/frontend/app.js:456)
- Not checked on screen: the panel did not appear for Joe Mentor on the local copy.
- Seen as Mark Marketing, for whom the panel appears. UI-6: Engagements by status colours each status differently (Active navy, Submitted gold, Assigned olive, Dormant purple and others), so colour no longer means one of the five fixed meanings: Active should be green, and gold is kept for the main action. (seen on screen)
- UI-22 and UI-32: Oldest unassigned engagements counts "4 rows"; the rule wants "4 engagements". (seen on screen)
- UI-4: The two number tiles leave a large empty block beneath them beside the tall chart. (seen on screen)

### Public pages panel

- Pass, in doubt: each public page is a link that opens in a new tab, with its short address in a code chip. That is navigation, not an action, so UI-9 is kept.

### The birthday greeting (a full-window cover after sign-in)

- ~~UI-18: The cover closes on a click anywhere and closes itself after 9 seconds. If it counts as a pop-up, the rule wants it closed only by its button. See Questions for Doug. (inferred from the code: portal/frontend/birthday.js:16, birthday.js:259)~~ Struck: ruled by question 12 (Doug, 12-10-26, option A): the greeting is a celebration, outside UI-18.
- UI-16: Three or more colleagues are named in one run, "Ada, Grace and Alan". The rule wants one per line. (inferred from the code: portal/frontend/birthday.js:156)
- UI-27: The greeting reads "… birthday today — take a moment to send your best wishes." It is an aside set off with a dash. (inferred from the code: portal/frontend/birthday.js:207)
- UI-27: The button reads "Continue →"; it says nothing about what it does. Close or *Go to my home page* would. (inferred from the code: portal/frontend/birthday.js:210)
- Not checked on screen: no birthday today.

### The sign-in page (signed out)

- UI-7: Under the chapter's name the page says "Sign in to access your applications.", a purpose line. The shared header does not fold it, because the home page keeps its own bar (choice 14). (inferred from the code: portal/frontend/index.html:24)
- UI-18: The sign-in box's server-unavailable words, "The server isn't responding right now. Please try again in a moment.", use "please" and say nothing of what happened. The rule wants what happened, why, and what to do. (inferred from the code: portal/frontend/app.js:552)
- The sign-in box's own failures (its warning panel, the Show button, the link-styled actions) are in shared code, and are listed under Shared pieces.
- Not checked on screen: Joe Mentor was signed in.

### The old home page (only when the new home page is off)

- UI-30: The old page draws its own "Signed in as" line and Sign out button, and no shared menu. The shared header leaves the home page alone, so a member on the old page has no Help, no My Settings item and no avatar. (inferred from the code: portal/frontend/index.html:33, frontend/shared/header.js:679)
- UI-7: The Directories and Documentation sections each have a purpose line under their title ("Open a directory to browse, preview, and edit records. …", "User guides for all of the … applications."). (inferred from the code: portal/frontend/index.html:73, index.html:84)
- UI-27: "Each opens in its own tab — clicking again brings you back to it." is an aside set off with a dash. (inferred from the code: portal/frontend/index.html:73)
- UI-34: The tile count badge is about 12 pixels (0.75rem to 0.8rem). (inferred from the code: portal/frontend/styles.css:239)
- Not checked on screen: the new home page is on locally.

## The event page (`/portal/events/{id}`)

- UI-10: "Register for this event" and "Cancel my registration" ask Yes or No in the box itself, not in a pop-up. (inferred from the code: portal/frontend/event.js:75)
- UI-18: The confirmation's buttons are a bare "Yes" and "No". (inferred from the code: portal/frontend/event.js:78)
- UI-9: "Cancel my registration" and the No are buttons styled as underlined blue links. (inferred from the code: portal/frontend/event.js:79, event.js:119)
- UI-29: An event that cannot be found, or a page that fails to load, shows its words in the "Message" pop-up (the bridge catches `pev__msg--error`) and leaves an empty page behind it. The rule wants the failure in place of the page, with Try again, Home and a reference. For a missing event it wants "This record does not exist or you do not have access to it." with a button back. (inferred from the code: portal/frontend/event.js:168, event.js:174)
- UI-30: The page keeps its own "← Back to the portal" link in its header. The shared header draws the Back, and "portal" is not the member's word; the member knows it as Home. (inferred from the code: portal/frontend/event.html:23)
- UI-27: "One click — we record it against your own contact record." has a dash aside and an internal word ("contact record"). (inferred from the code: portal/frontend/event.js:148)
- UI-27: "The public webinar pages are not switched on in this deployment" uses internal words ("switched on", "deployment"). (inferred from the code: portal/frontend/event.js:103)
- ~~UI-4: The summary and the overview are capped at 75 characters wide. That may be a reading measure for prose, not a page cap; see Questions for Doug. (inferred from the code: portal/frontend/event.css:44, event.css:60)~~ Struck: ruled by question 4 (Doug, 12-10-26, option A): a block of running text may be held to about 75 characters a line; never a field, grid or panel.
- Pass, in doubt: a failed register or cancel is written as `pev__result--error`, which the bridge catches and shows as a pop-up.
- Not checked on screen: the events rail did not appear, so there was no event to open.

## Help (the pop-up from the menu, and F1)

- UI-18: About opens a second pop-up on top of Help, and Report a defect and Request an enhancement do the same. After a report is sent, a third pop-up ("Your message has been sent. Thank you.") opens over Help. The rule wants one pop-up at a time. (seen on screen; code: frontend/shared/header.js:262, header.js:320, header.js:336)
- UI-18: A sent report is confirmed in its own pop-up. That is a success with nothing to decide, which the rule wants shown on the pressed button. (inferred from the code: frontend/shared/header.js:336)
- UI-8: Pressing Ask with an empty question box does nothing but put the cursor in the box. The rule wants the reason said, here "Type a question first." (inferred from the code: frontend/shared/header.js:293)
- UI-27: The help agent is told to write button names in bold and steps as numbered lists, which it writes in Markdown. Help shows the answer as plain text, so the member sees the asterisks, as in "Press **Save**". (inferred from the code: helpdesk/agent.py:74, frontend/shared/header.js:304)
- UI-33: Help's question, its report forms and About send their requests past the header's sign-in watch (`realFetch`). With an ended sign-in, Ask shows the server's raw words "Not authenticated." instead of the "Sign in again" pop-up, and a report says "That could not be sent." (inferred from the code: frontend/shared/header.js:298, header.js:304, header.js:328, helpdesk/router.py:39)
- UI-29: When the help service answers with an error and no `words`, its `detail` is shown as it comes, which may be raw text. (inferred from the code: frontend/shared/header.js:304)
- UI-28: The question box and the report box are labelled only for screen readers, with a hint inside the box ("Ask about this page"). The rule wants a visible label above each field. (seen on screen; code: frontend/shared/header.js:280, header.js:318)
- UI-18: The report form's main button reads "Send". It is a verb, but the rule's examples name the thing: *Send report*, *Send request*. (inferred from the code: frontend/shared/header.js:323)
- UI-18: F1 pressed while Help is already open opens a second Help over it. (seen on screen; code: frontend/shared/header.js:143)
- UI-20: *Report a defect* and *Request an enhancement* are small buttons with a dark outline in another typeface, unlike every other button in Help. The rule wants the pale navy fill of the other buttons. (seen on screen)
- UI-30 and choice 11, in doubt: Joe Mentor is a training sign-in (`@bma.test`), but the menu shows no "Training sign-in" tag, the avatar is navy rather than amber, and About says "Training sign-in: No". This may be because the local copy has no Sandbox address domain set; check it on the Association's own system. (seen on screen)

### What's new (inside Help)

- UI-32: Each item's date is shown as written in the file, "Dec 2026", not through the shared formatter. With month-only dates that may be intended. (inferred from the code: frontend/shared/header.js:252, frontend/shared/whats-new.json:3)
- UI-29: "What's new could not load." has no Try again button. (inferred from the code: frontend/shared/header.js:258)

### About (the pop-up from Help)

- UI-18: About opens over Help, a second window (see Help). (seen on screen; code: frontend/shared/header.js:262)
- UI-16: Teams are joined with commas into one line. A member in three or more teams gets a run-on list; the rule wants one per line. (inferred from the code: frontend/shared/header.js:355)
- UI-32: Time is the browser's raw `Date.toString()`, as "Thu Dec 10 2026 18:30:00 GMT-0500 (Eastern Standard Time)". The rule wants `Dec 10, 2026 6:30 PM`, with a time zone where it matters. (seen on screen; code: frontend/shared/header.js:361)
- UI-27: System shows the internal word as it comes from `/healthz` ("production", "test", "dev"), in lower case. (seen on screen; code: frontend/shared/header.js:359)
- UI-24: Each label sits beside its value. The rule wants the label above its value. (seen on screen)

### Report a defect, Request an enhancement (pop-ups from Help)

- These are listed under Help: the stacked pop-ups, the success pop-up, the hidden label, the "Send" button and the ended sign-in.
- UI-18 and UI-4: The text box runs past the pop-up's right edge, and a horizontal scroll bar appears above the buttons. The rule wants the box inside the pop-up, with nothing scrolling sideways. (seen on screen)

## My settings (`/mysettings/`)

### The page as a whole

- UI-18: Every message on this page is written as a line under its control (`ms__note`, with `role="status"` and the class `ms__note--bad` for a failure). Neither the role nor the class is one the bridge catches, so every failure stays on the page: a text size, date format, digest or home-page reset not saved; a password refused; details or a picture not saved. The rule wants a failure in a message pop-up. (inferred from the code: mysettings/frontend/app.js:53, app.js:97, app.js:133, app.js:183, app.js:252, app.js:301, app.js:341, app.js:374, app.js:410)
- UI-18: Successes are written as sentences under the control ("Saved. Every page you open now uses Large text.", "Done. Every section of your home page is shown and open again.", "Saved.", "Removed."). The rule wants them on the pressed button. Deferred by choice 7. (inferred from the code: mysettings/frontend/app.js:131, app.js:95, app.js:300, app.js:310, app.js:337, app.js:408)
- UI-7: Four panels have a purpose sentence under their title: Text size ("Makes every page of the applications larger. …"), Date format ("How dates are shown on every page. …"), Home page ("Shows and opens every section of your home page again, …") and My access ("Your teams decide which applications you can open. …"). The rule wants the title, then the content. (seen on screen; code: mysettings/frontend/index.html:37, index.html:46, index.html:94, mysettings/frontend/app.js:429)
- UI-29: When the page cannot load, it shows "My settings could not be loaded: " with the raw server words and "Reload the page to try again." The words go to a pop-up through the bridge, which leaves only a "Return to the home page" link behind. The rule wants the failure in place of the page, with Try again, Home and a reference. (inferred from the code: mysettings/frontend/app.js:483, mysettings/frontend/index.html:28)
- UI-27: "My settings is not switched on for this system." names a switch. The rule wants no setting or switch names. (inferred from the code: mysettings/frontend/app.js:482)
- UI-27: The page and its tab title say "My settings"; the shared menu says "My Settings". The rule wants one name, spelt one way. (inferred from the code: mysettings/frontend/index.html:7, index.html:18, frontend/shared/header.js:181)
- UI-27: The server's ended-sign-in words, "Your session has expired — please sign in again.", have a dash aside and "please". (inferred from the code: mysettings/router.py:186, router.py:242, router.py:349)

### Text size and Date format panels

- UI-20: The choices (Standard, Large, Larger; the three date formats) are white boxes with a thin grey border on a white panel, so they have no fill that stands out from their background. The chosen one is a pale tint. The rule wants every button filled. (seen on screen; code: mysettings/frontend/styles.css:19)
- UI-34: Each set of choices is announced as a radio group, but the arrow keys do not move between choices as a radio group's do; each choice is a separate Tab stop. (inferred from the code: mysettings/frontend/app.js:85, app.js:125, mysettings/frontend/index.html:38)
- UI-27: "This system has no database, so your choices apply in this browser only." uses an internal word ("database"). (inferred from the code: mysettings/frontend/app.js:471)

### Password panel

- ~~UI-10: Changing the password is a form drawn on the page, not a pop-up opened by an action. See Questions for Doug. (inferred from the code: mysettings/frontend/index.html:55)~~ Struck: ruled by question 10 (Doug, 12-10-26, option A): a settings page may keep its forms on the page.
- UI-16: The CRM's password rules are joined with commas into one sentence ("The CRM asks for at least 8 characters, a number, a capital letter, …"), and a refused password names them joined by semicolons. The rule wants one per line. (inferred from the code: mysettings/frontend/app.js:155, mysettings/router.py:193)
- UI-28: The three fields carry no "Required" after their labels, and are checked only on Save, not as each field is left. (seen on screen; code: mysettings/frontend/index.html:59, mysettings/frontend/app.js:169)
- UI-27: "The CRM could not change your password just now. … Try again in a minute; if it fails again, tell …" carries "just now", which choice 36 removed elsewhere, and two ideas joined by a semicolon. (inferred from the code: mysettings/router.py:200)
- On the page as a whole, UI-4 and UI-6: The panels sit four to a row at fixed widths of about a fifth of the window, each as tall as its contents, so the page shows large empty gaps under the shorter panels and on the right. (seen on screen)
- UI-27: Under the fields the panel reads "The CRM sets no rules for passwords beyond not being empty", which names the system and describes its settings. The rule wants the member's words, such as "Any password you choose is accepted." (seen on screen)

### My details panel

- UI-28: The name and phone form is not the shared Edit form: no "Required" (the server refuses an empty name), no check as a field is left, no tidying of the phone number when it is left, no draft kept, and no "Discard your changes?" on leaving. (inferred from the code: mysettings/frontend/app.js:213, mysettings/router.py:415, router.py:422)
- UI-24: When the member may not edit their details, they are shown in grey read-only input boxes. The rule wants read-only details as a small grey label above a strong value. (inferred from the code: mysettings/frontend/app.js:226, mysettings/frontend/styles.css:42)
- UI-10: "Remove the picture" removes it at once, with no pop-up asking first. (inferred from the code: mysettings/frontend/app.js:306)
- UI-29: A failed read shows "Your details could not be read: " with the raw server words and no Try again button. (inferred from the code: mysettings/frontend/app.js:258)
- UI-34: "No picture" in the empty picture circle is about 12.8 pixels (0.8rem). (inferred from the code: mysettings/frontend/styles.css:39)

### Notifications panel

- UI-29: A failed read of the training reminders shows the raw server words and "Reload the page to try again", with no Try again button. (inferred from the code: mysettings/frontend/app.js:384)
- UI-27: After Remind me again, the row reads "… — you will be reminded again.", an aside set off with a dash. (inferred from the code: mysettings/frontend/app.js:372)
- UI-27: A failure reads " Not changed: " followed by the raw server words, a fragment. (inferred from the code: mysettings/frontend/app.js:374)

### Home page panel

- UI-27: The success line starts with the fragment "Done." (inferred from the code: mysettings/frontend/app.js:408)

### My access panel

- UI-30: The applications are links with each application's own tab name, so from My settings they open in other tabs. Inside an application the rule wants pages in the same tab. This is in doubt: these are other applications, which the home page would open in their own tabs. (inferred from the code: mysettings/frontend/app.js:443)
- Pass, in doubt: teams, applications and directories are each a list of chips, one item to a chip, which keeps UI-16.

## Client, Partner and Funder Management: all three (`sessions/`)

### The record list (`/mentorsessions/`, `/partnersessions/`, `/sponsorsessions/`)

- UI-18: Every message from the list is written onto the page above the grid: a failed load, a refused or stale Accept, "Engagement accepted", and the quick add's "Partner … created" with its "Open it →" link. The line is `sx__notice` with `role="status"`, which the bridge (choice 5) does not catch. The rule wants a pop-up for a failure or warning, and the pressed button for a plain success. (inferred from the code: sessions/frontend/app.js:158, app.js:461, app.js:768, app.js:773, app.js:7368)
- UI-18: The warning that the member's login is linked to several mentor profiles sits on the page as an amber line (`profileNotice`, `role="status"`), not in a pop-up. (inferred from the code: sessions/frontend/index.html:71, app.js:522)
- UI-16: That same warning joins every profile's name with commas in one sentence ("linked to 3 mentor profiles: A (Active), B (Inactive), C"). The rule wants one per line. (inferred from the code: sessions/frontend/app.js:518)
- UI-29: When the session field definitions fail to load, the message ends with the server's raw words in brackets, such as "(Request failed (500))". The rule wants plain words and no technical detail. (seen on screen; code: sessions/frontend/app.js:461, app.js:135)
- UI-29: A search or filter that finds nothing shows the same line as an empty list, "No client engagements found." (or "No partners found.", "No funders found."). It does not name what was searched and offers no Clear search or Clear filters. An empty list does not offer its first action: Partner and Funder Management do not offer **Add a partner** or **Add a funder** there, and Client Management does not say that clients appear when staff assign one. (inferred from the code: sessions/frontend/app.js:671, sessions/config.py:671, config.py:798, config.py:946)
- UI-29: A whole page that fails (the boot read, or a refused team) is replaced by a red line and a link "Return to the sign-in page". The bridge lifts the red line into a pop-up, which leaves only the link on the page. The rule wants what happened, **Try again**, **Home** and a reference to copy. A refused team shows the server's words, not "Client Management is for the Mentor Team. Ask a staff administrator if you need it." (inferred from the code: sessions/frontend/index.html:37, app.js:145)
- UI-5: The toolbar runs Search first, then the Status filter, then an "Unread only" checkbox, then Refresh and the add button. The rule wants the filters first, each a drop-down list, then Search. The Unread filter is a checkbox, not a drop-down list (UI-31). (seen on screen; code: sessions/frontend/index.html:54)
- UI-31: The count reads "Showing 12 of 40", with no noun, and "Showing 40 of 40" when nothing is hidden. The rule wants "12 of 40 engagements" while something is hidden, and "40 engagements" otherwise. Search covers only the configured columns, not every column shown, and has no Clear button. Search and selection come with the conversion (choice 19). (seen on screen; code: sessions/frontend/app.js:669, app.js:578)
- UI-32: The grid's date columns show the stored value cut to `2026-12-09`, and date-time columns are formatted by hand ("Mon, Aug 4 — 3:30 PM"). The rule wants `Dec 9, 2026` and the shared formatter. Deferred by choice 26. (seen on screen; code: sessions/frontend/app.js:754, app.js:719, app.js:1666)
- UI-9: The Company, Contact and Mentor cells are buttons drawn as blue text (`sx__link`); a click opens a pop-up, not another page. The rule says blue text only ever goes to another page. (seen on screen; code: sessions/frontend/app.js:703, app.js:715, app.js:726, sessions/frontend/styles.css:62)
- UI-10: Client Management's Accept, on a Pending Acceptance row, is a two-step button: the first click changes its words to "Accept — set to Assigned?", the second acts. The rule wants a confirmation pop-up. It is also drawn as link text (UI-9). (inferred from the code: sessions/frontend/app.js:753)
- ~~UI-8: The quick add button (**Add a partner**, **Add a funder**) is hidden when the quick add switch is off, not shown and explained. See Questions for Doug. (inferred from the code: sessions/frontend/index.html:67, app.js:6974)~~ Struck: ruled by question 2 (Doug, 12-10-26, option A): an action whose feature is switched off, or whose CRM field does not exist, is left out by design.
- UI-36: Client records open in their own named tab, as UI-30 wants; this was looked at and passes. Partner and funder records do the same. (inferred from the code: sessions/frontend/app.js:695)
- UI-6: The Status column is plain grey text. The rule wants status shown as a coloured chip with its word, as the home page's My clients grid already does. (seen on screen)
- UI-27: The Client column shows the CRM's record names, such as "Verdigris Ceramics — Client Profile". The rule wants the member's words, such as the client's name alone. (seen on screen)
- UI-18: The company, contact and mentor pop-ups opened from the grid are small cards about a quarter of the window, with a corner × and no button at the foot, and a click outside closes them. The rule wants a large pop-up closed only by Close. (seen on screen)
- UI-35: At 700 pixels the grid keeps all ten columns, so names break in the middle of words ("Verdi / gris / Cera / mics"). The rule wants the key columns kept and the rest behind a **Columns** choice. (seen on screen)
- UI-18 and UI-29, seen in Funder Management as Sally Sponsor: the list opens with a red line on the page, "Could not load the session field definitions, so editing is unavailable. Refresh to retry. (Request failed (500))". The bridge does not raise it. The 500 itself is a live fault, not only wording; see Questions for Doug. (seen on screen)
- UI-27 and UI-29, seen in Funder Management as Sally Sponsor: opening any funder record shows only a "Message" pop-up, "Could not load record: your CRM role is missing read access to CSponsorProfile records — ask BMA staff to grant it.", over a blank page with "Return to the sign-in page". It names the CRM's internal record type; the rule wants "This record does not exist or you do not have access to it." with a button back to the list. (seen on screen)
- Not checked: the funder record and its Contributions and Grants tabs and their pop-ups, because Sally Sponsor cannot open a funder record on the Association's training system (above).

### A record, the page as a whole (`/…/record/{id}`)

- UI-25: No designed View screen. A client engagement is read across an Overview of fact cards and a Details tab built from field lists and curated rows, and edited section by section in place. The rule wants a designed View screen with the fields marked *Always shown* or *Shown when filled*, and Edit as a pop-up. One failure for the client engagement record. (inferred from the code: sessions/frontend/app.js:829, app.js:2981)
- UI-25: The same for the partner record. (inferred from the code: sessions/frontend/app.js:829, app.js:2981)
- UI-25: The same for the funder record. (inferred from the code: sessions/frontend/app.js:829, app.js:2981)
- UI-36: The record opens on **Overview**, not **Details**. Overview comes first and Details second. (seen on screen; code: sessions/frontend/app.js:822, sessions/router.py:276)
- UI-36: The tab order is Overview, Details, Sessions, the work tabs, then **Communications** before **Documents**, then Analytics and History. The rule wants Details first, the work tabs, then Contacts, Documents, Communications, Analytics, History. There is no Contacts tab: the contacts are inside Details. (seen on screen; code: sessions/router.py:276, router.py:294)
- UI-36: No tab shows a count except Communications, which reads "Communications (2)" for unread conversations. Sessions, Contacts, Documents and the rest show none. (seen on screen; code: sessions/frontend/app.js:2160)
- UI-36: The open tab is not part of the page's address. `?tab=` is read once when the page opens, but clicking a tab does not change the address, so reloading lands back on Overview. The tab bar does not stay in view while a tab scrolls. (seen on screen; code: sessions/frontend/app.js:290, app.js:820, sessions/frontend/styles.css:96)
- UI-30: The browser tab's title is "Riverside Bakery — {{abbr}}", the chapter's acronym, not the application. The rule wants "Riverside Bakery · Client Management". (seen on screen; code: sessions/frontend/app.js:811)
- UI-29: A record that is gone or not readable shows the server's own words, such as "Not found" or a 403 message, in place of the page. The rule wants "This record does not exist or you do not have access to it." with a button back to the list. (inferred from the code: sessions/frontend/app.js:808, sessions/router.py:617)
- UI-18: The blocked-tab screen ("This record is already open in another browser tab.") is bridged into a pop-up, which leaves the explanation paragraph and **Reload this tab** on an otherwise empty page. It reads "please continue working" (UI-27: filler). Passed as a pop-up in doubt; listed so phase 6 decides whether the screen stays. (inferred from the code: sessions/frontend/index.html:45)
- UI-33: The page sends the member away to the portal's sign-in when a request answers 401 and the shared sign-in pop-up was cancelled or could not run, and for a document upload, which uses `XMLHttpRequest` and so is never seen by the header's sign-in wrapper. The rule says a page never sends a member away to sign in. (inferred from the code: sessions/frontend/app.js:144, app.js:2034, frontend/shared/header.js:123)
- UI-18: Messages from the record page are written onto the page in `detailNotice` (and each tab's own notice line), not in pop-ups: a refused or failed status change, a failed Discussion comment, a session saved with a failed calendar invitation, an engagement that could not be made Active. None of them is caught by the bridge. (inferred from the code: sessions/frontend/app.js:158, app.js:1482, app.js:944, app.js:8618)
- UI-18: Successes such as "Status changed to Active.", "Notes saved." and "Session saved." are written onto the page, not on the pressed button. Deferred by choice 7. (inferred from the code: sessions/frontend/app.js:1475, app.js:1207, app.js:8618)
- UI-34: Form labels throughout the page are not tied to their inputs: the Details edit forms, the session editor, the contribution, grant, deliverable and quick add forms all draw a `<label>` with no `for` and the input beside it, not inside it. A screen reader reads the input with no name. Only the feedback survey's contact picker is tied. (inferred from the code: sessions/frontend/app.js:3790, app.js:8001, app.js:6329, app.js:7110, app.js:5065)
- UI-34: Much text is under 13 pixels: chips and tags at 0.72 to 0.78 rem (about 11.5 to 12.5 pixels), the row buttons at 12.5 pixels, the Next session label, the unread chips. (inferred from the code: sessions/frontend/styles.css:35, styles.css:245, styles.css:301, styles.css:487)
- UI-20 and choice 4: The Evaluations, Feedback and Communications tabs each show a second gold button (**Send Evaluation**, **Send feedback survey**, **Compose**) beside the page's gold **+ Add session**. The rule wants one gold button on the page. (seen on screen)
- UI-6: The status is a green chip on the Overview and a navy chip on the Details strip. The rule wants Active in green everywhere. (seen on screen)
- On the Analytics tab: UI-22 and UI-32: The Recent sessions panel's count reads "8 rows". The rule wants the count with its noun, "8 sessions". (seen on screen)

### Overview tab

- ~~UI-24: The fact cards put the label beside its value in a 9rem column, and the value is barely larger than the label (0.9 against 0.82 rem). The rule wants the label above, small and grey, and the value below, larger and semibold. An empty value reads "—", not "Not set". (inferred from the code: sessions/frontend/styles.css:426, app.js:1405)~~ Struck: wrong for the facts down the left of the Overview; the screen shows each label above a bold value.
- UI-32: Date facts show `2026-12-09`, and date-time facts `2026-12-09 14:30` on a 24-hour clock, formatted by hand. The rule wants `Dec 9, 2026` and `2:30 PM`. Deferred by choice 26. (inferred from the code: sessions/frontend/app.js:1403, app.js:757)
- UI-9: Linked facts (the primary contact, the company) and the Other contacts names are buttons drawn as dotted-underline blue text that open a pop-up. (seen on screen; code: sessions/frontend/app.js:1387, app.js:1276, sessions/frontend/styles.css:478)
- UI-34: The status badge that changes the status is a `<span>` with a click handler. It cannot be reached with the keyboard and has no role. The menu it opens closes on a click elsewhere but has no Escape or arrow keys. (inferred from the code: sessions/frontend/app.js:1412, app.js:1423)
- UI-29: When the status options fail to load, the menu shows the server's raw words. (inferred from the code: sessions/frontend/app.js:1446)
- UI-10 and UI-28: The record notes (**Edit** on Client notes, Partner Notes, Funder Notes) turn into an editor in place on the Overview, with Save and Cancel at its top and foot. The rule wants Edit to open a pop-up. (inferred from the code: sessions/frontend/app.js:1159)
- UI-18: Cancel on the notes editor with changes turns into "Discard changes?" and needs a second click, rather than asking in a pop-up's foot. A failed save is written below the editor as `sx__notice is-error`, which the bridge does not catch. (inferred from the code: sessions/frontend/app.js:1188, app.js:1213)
- UI-21: A double-click on the notes panel opens the full notes window, not a copy of the notes. That exception is not recorded in the application's own rules (`sessions/CLAUDE.md`), as UI-21 requires. (inferred from the code: sessions/frontend/app.js:1064)
- UI-18: The full notes window ("View") is a hand-built overlay: its Close sits in the top corner of the header, not in a foot, and a click outside closes it. Deferred look by choice 8; listed for the work. (inferred from the code: sessions/frontend/app.js:1130)
- UI-10: **Refer to a partner** (client engagements) opens a picker and **Record the referral** button inside the Partners and funders card, not a pop-up. Its messages ("Choose the partner…", "Recorded: …", and the server's words on a failure) are written as grey text in the card. (inferred from the code: sessions/frontend/app.js:1328, app.js:1344)
- UI-29: The Partners and funders card disappears without a word when its read fails. (inferred from the code: sessions/frontend/app.js:1309)
- UI-7: The Discussion pane's title is followed by the line "internal · staff only". (seen on screen; code: sessions/frontend/app.js:909)
- UI-8: **Comment** with an empty box does nothing but put the cursor in the box; it names nothing. The rule wants a message saying what is missing. (inferred from the code: sessions/frontend/app.js:932)
- UI-27: "No comments yet — start the thread for the team." uses a dash aside. (seen on screen; code: sessions/frontend/app.js:916)
- UI-32: Comment times and the Next session date are formatted by hand. Deferred by choice 26. (inferred from the code: sessions/frontend/app.js:869, app.js:976)
- UI-6: The Engagement Notes box is tinted amber with a gold edge, though nothing in it is missing or waiting. The rule keeps amber for missing, waiting or to be acknowledged. (seen on screen)
- UI-20: The **View** and **Edit** buttons on the Engagement Notes box and on every session card are white with a dark outline, an outline only. (seen on screen)
- UI-32: Session cards read "Saturday, November 21 — 10:00 AM", without the year. (seen on screen)
- UI-27: A scheduled session's card reads "Scheduled — notes are recorded when the session is held.", an aside set off with a dash. (seen on screen)

### Details tab

- UI-10 and UI-28: **Edit** on the summary strip, the Company card, the profile card and each contact row turns that section into a form in place, with Save and Cancel above and below. The rule wants a pop-up. (inferred from the code: sessions/frontend/app.js:3597, app.js:3891, app.js:4200)
- UI-18: A failed section save is written under the form in the `sx__dpanel-error` line, which the bridge does not catch. A refusal of Edit for lack of permission ("You don't have permission to edit …") is written in `detailsNotice`, also not caught. (inferred from the code: sessions/frontend/app.js:3625, app.js:3756, app.js:3834)
- UI-18: Cancel on a changed section form needs a second click ("Discard changes?") rather than asking in a pop-up's foot. (inferred from the code: sessions/frontend/app.js:3638)
- UI-28: The section forms mark nothing *Required*, check nothing when a field is left, and keep drafts in the browser's own storage for 7 days, not in the application's database. Deferred: the shared Edit pop-up exists only on the pilot. (inferred from the code: sessions/frontend/app.js:50, app.js:3786)
- UI-11: Date fields in the section forms (engagement start, hold end, close date, partnership start and agreement dates, formation date and others) are the browser's own date box. The rule wants the shared date control. (inferred from the code: sessions/frontend/app.js:8096)
- UI-24: The read-only fields use the same label-beside-value rows as the Overview, and an empty one reads "—". (seen on screen; code: sessions/frontend/app.js:3762)
- UI-16: The summary strip and the client profile card join lists with commas: a multiple-choice value ("Focus areas: Marketing, Finance, Hiring"), "Sells: Consumers, Businesses", and the "Entity" row. (inferred from the code: sessions/frontend/app.js:3942, app.js:4071, app.js:4061)
- UI-32: The strip's dates are formatted by hand ("December 9, 2026", "formed March 2021"). Deferred by choice 26. (seen on screen; code: sessions/frontend/app.js:3803)
- UI-27: A section the member's role cannot read says "Your CRM role can't view this (no read access to CEngagement records)", naming the CRM's internal record name. (inferred from the code: sessions/frontend/app.js:3883)
- UI-8: The read-only Mentor field in the engagement form is a disabled text box. It is not a button, so UI-8 does not strictly apply; it was looked at. (inferred from the code: sessions/frontend/app.js:3383)
- UI-13: Every address block in the forms wires the address paste; this was looked at and passes. (inferred from the code: sessions/frontend/app.js:3586)
- UI-7: The partner's Client intake link card has a help sentence directly under its title ("Give this link to the partner…"). (inferred from the code: sessions/frontend/app.js:3019)
- UI-9 and UI-20: The contacts tables' **Edit**, **Make primary** and **Remove** are bare text with no fill or border, 12.5 pixels, underlined on hover: actions drawn as links. The section **Edit** and **+ Add** buttons (`sxd__btn`) are white with a navy outline, which on a white card is an outline only. (seen on screen; code: sessions/frontend/styles.css:245, styles.css:171)
- UI-10: **Remove** on a contact row is a two-step button ("Really remove?"), not a confirmation pop-up. (inferred from the code: sessions/frontend/app.js:4383)
- UI-10: **Add Client Contacts** / **+ Add** opens a small menu, then "Select existing contact…" or "Create new contact…" draws a search panel or a whole contact form inside the card, above the contacts table. **Add Co-Mentors** draws a picker in the card. The rule wants every action in a pop-up, never a form above a grid. (inferred from the code: sessions/frontend/app.js:4404, app.js:4461, app.js:4519, app.js:4565)
- UI-8: **Add** in the co-mentor picker does nothing when no one is chosen. (inferred from the code: sessions/frontend/app.js:4582)
- UI-18: The add panels write their failures into `sx__dpanel-error` lines in the card, and successes ("Contact linked.", "Contact created and linked.") onto the page; neither is caught by the bridge. (inferred from the code: sessions/frontend/app.js:4488, app.js:4555, app.js:4595, app.js:4544)
- UI-28: The new contact form asks for "a first or last name" only on Save, in one line under the form. (inferred from the code: sessions/frontend/app.js:4538)
- UI-14: Email addresses in the contacts tables and the Company card are compose links; their `href` is `mailto:`, used only when sending is off. Looked at; passes. (inferred from the code: sessions/frontend/app.js:2770)

### Sessions tab

- UI-9: The session's name is a button drawn as link text; it opens the session's read view inside the page. (inferred from the code: sessions/frontend/app.js:4617)
- UI-16: The Participants column joins every name with commas. (inferred from the code: sessions/frontend/app.js:4628)
- UI-32: When shows `2026-12-09 14:30`, by hand and on a 24-hour clock. The rule wants `Wed, Dec 9, 2026` and `2:30 PM`. Deferred by choice 26. (seen on screen; code: sessions/frontend/app.js:4626)

### A session, read view (inside the record page)

- UI-25: The session's read view is a designed card (date band, status chip, notes, action items), which is the right idea, but its **Edit** opens a whole page, not a pop-up, and no field is marked *Always shown* or *Shown when filled*. One failure for the session record. (inferred from the code: sessions/frontend/app.js:7424, sessions/frontend/index.html:533)
- UI-8: The previous and next session buttons are disabled at the first and last session. The rule wants them active, with a message. (inferred from the code: sessions/frontend/app.js:7437)
- UI-30: The page's **← Back** does not say where it returns. The rule wants "← Back to …". (inferred from the code: sessions/frontend/index.html:535)
- UI-18: A failed load is written in `viewNotice`, not caught by the bridge. (inferred from the code: sessions/frontend/app.js:7419)
- UI-32: The date band is hand-formatted ("Monday, August 4 — 3:30 PM–4:30 PM"). Deferred by choice 26. (inferred from the code: sessions/frontend/app.js:7549)

### New session and Edit session (inside the record page)

- UI-25 and UI-28: The session editor is a whole page in place of the record, with its own tabs, not an Edit pop-up. (inferred from the code: sessions/frontend/index.html:515, app.js:7835)
- UI-28: Required fields carry a red asterisk, not the word *Required*. The check runs only on Save and lists every missing field in one line ("Please complete: Date, Status"), not under each field (UI-16 as well). (inferred from the code: sessions/frontend/app.js:8003, app.js:8472)
- UI-18: That line and a failed save are written in `editorNotice`, not caught by the bridge. A failed save of an unexplained kind reads "The save failed (server error 500)" (UI-29). (inferred from the code: sessions/frontend/app.js:8472, app.js:8627)
- UI-7: The Attendees panel's title is followed by "Which of this record's contacts attended (or are invited to) the session." (inferred from the code: sessions/frontend/index.html:526)
- UI-30: **← Back to record** names the record only as "record". (inferred from the code: sessions/frontend/index.html:517)
- UI-10: Leaving the editor uses the browser's own "Leave site?" warning when the tab closes with changes (`beforeunload`). UI-28 says that warning is never used. (inferred from the code: sessions/frontend/app.js:68)
- UI-18: The **Unsaved changes**, **Create a calendar invite?** and **Schedule the next session** questions are hand-built pop-ups that close on a click outside. Their button order (action, second action, **Keep editing** rightmost) follows choice 9. Deferred look by choice 8. (inferred from the code: sessions/frontend/index.html:752, index.html:767, app.js:218, app.js:223)
- UI-18 and UI-29: After a save, warnings that matter (the calendar invitation failed, the follow-up session could not be made, the engagement could not be made Active) are appended to the success line on the record page with "unknown error" or the server's words, in red but on the page. (inferred from the code: sessions/frontend/app.js:8583, app.js:8590, app.js:8603)
- UI-27: The save messages carry dash asides ("Session saved — calendar invitations sent."). (inferred from the code: sessions/frontend/app.js:8606)
- UI-11: The date-and-time fields use `CBMDateTime`; looked at, passes. Date-only session fields, if any, use the browser's date box (the same builder as Details). (inferred from the code: sessions/frontend/app.js:8098)

### Documents tab

- ~~UI-8: **Upload document…** and **Include archived** are hidden when the documents switch is off, and the tab says "Document management is coming soon." See Questions for Doug. (seen on screen; code: sessions/frontend/app.js:1701)~~ Struck: ruled by question 2 (Doug, 12-10-26, option A): an action whose feature is switched off, or whose CRM field does not exist, is left out by design.
- UI-10: Choosing a file draws a row above the grid (the file's name, a Type list, **Upload**, **Cancel**), not a pop-up. (inferred from the code: sessions/frontend/index.html:496, app.js:2010)
- UI-18: Messages from the tab are written in `docsNotice`, not caught by the bridge: a file over the size limit, "Document uploaded.", a failed upload, a failed archive, "has no Google Drive address on record". (inferred from the code: sessions/frontend/app.js:2001, app.js:2043, app.js:1787, app.js:1830)
- UI-10: **Archive** and **Restore** are two-step buttons ("Really archive?"), not a confirmation pop-up. (inferred from the code: sessions/frontend/app.js:1812)
- UI-9: Each row carries four buttons (**View**, **Download**, **Open in Drive**, **Archive**). The rule wants one main action with **Other Actions ▾** for the rest. (inferred from the code: sessions/frontend/app.js:1771)
- UI-29: A failed list shows the server's raw words in a red line (bridged into a pop-up), with no Try again. (inferred from the code: sessions/frontend/app.js:1733)
- UI-27: "No documents yet — use Upload document to add the first one." uses a dash aside and names the button differently from its label, **Upload document…**. (inferred from the code: sessions/frontend/app.js:1756)
- UI-32: Uploaded is hand-formatted. Deferred by choice 26. (inferred from the code: sessions/frontend/app.js:1767)

### Document viewer pop-up (Documents tab, View)

- UI-18: An × in the corner closes it, and so does a click outside. **Download original** and **Open in Drive** sit in the header, and there is no foot with a **Close**. **Open in Drive** is hidden when the file has no Drive address (UI-8). Its size is capped at 90rem (UI-18 wants about 90% of the window). Deferred look by choice 8. (inferred from the code: sessions/frontend/index.html:734, app.js:1925, app.js:1955, sessions/frontend/styles.css:862)

### Communications tab

- ~~UI-8: **+ Add emails…** is hidden while email sync is off. (inferred from the code: sessions/frontend/app.js:2551)~~ Struck: ruled by question 2 (Doug, 12-10-26, option A): an action whose feature is switched off, or whose CRM field does not exist, is left out by design.
- UI-27 and UI-3: With email sync off, the tab shows sample messages and a banner, "Email integration with the CRM is still being designed — the messages below are examples…". The sample messages carry the address `mentor@cbmentors.org`, one chapter's own domain, on every chapter's page. (seen on screen; code: sessions/frontend/index.html:469, app.js:2516)
- UI-29: A failed conversation list shows the server's raw words. (inferred from the code: sessions/frontend/app.js:2104)
- UI-16: The Participants column is one comma-joined string from the server. (inferred from the code: sessions/frontend/app.js:2140)
- UI-27: Chip tooltips read "the last email did NOT reach the recipient" and "the ball is in your court". (inferred from the code: sessions/frontend/app.js:2128, app.js:2132)
- UI-32: Last activity is hand-formatted. Deferred by choice 26. (inferred from the code: sessions/frontend/app.js:2144)

### Conversation pop-up (Communications tab, a row)

- UI-18: An × closes it, and so does a click outside. The foot's order (Reply, Reply all, Forward, Not related, **Close** rightmost) is right. Deferred look by choice 8. (inferred from the code: sessions/frontend/index.html:716, app.js:213, app.js:2413)
- UI-10: **Not related — remove** is a two-step button ("Really remove from this record?"), and a failure is written onto the button itself. (inferred from the code: sessions/frontend/app.js:2430)
- UI-29: A conversation that fails to load shows the server's raw words. (inferred from the code: sessions/frontend/app.js:2295)
- UI-16: View original lists the attachments in one comma-joined line. (inferred from the code: sessions/frontend/app.js:2255)

### Add emails pop-up (Communications tab)

- UI-8: **Search** with an empty box does nothing. (inferred from the code: sessions/frontend/app.js:2462)
- UI-18: A failed **Add to this record** writes the server's words onto the button itself. (inferred from the code: sessions/frontend/app.js:2488)

### Discard this draft? (closing the composer with typing)

- UI-18: The question opens a second pop-up (`confirmModal`) over the composer. The rule wants it in the composer's foot, in place of its buttons, never a second window. (inferred from the code: sessions/frontend/app.js:2625, app.js:2588)

### Contact, company and mentor pop-ups (a name on the grid, the Overview or the contacts tables)

- UI-25: The contact pop-up is generated from a list of fields, not a designed View screen. One failure for the contact record as this application shows it. (inferred from the code: sessions/frontend/app.js:2846)
- UI-18: An × closes it and so does a click outside; **Copy** sits in the header; there is no foot with **Close**. Deferred look by choice 8. (inferred from the code: sessions/frontend/index.html:698, app.js:208)
- UI-24: Labels sit beside values; an empty value reads "—". (inferred from the code: sessions/frontend/app.js:2846, app.js:2919)
- UI-29: A contact the member may not see reads "You don't have permission to view this record.", and a gone one shows the server's words. The rule wants the same words for both. (inferred from the code: sessions/frontend/app.js:2863, app.js:2840)
- UI-32: Dates show `2026-12-09`. Deferred by choice 26. (inferred from the code: sessions/frontend/app.js:2914)

### Analytics tab

- UI-29: A failed dashboard shows the server's raw words, and a panel that cannot draw says "Could not render this panel." with no Try again. (inferred from the code: sessions/frontend/app.js:4802, app.js:4760)

## Client Management only (`/mentorsessions/`)

### Events tab (client engagements)

- UI-16: Who attended joins the people's names with commas. (inferred from the code: sessions/frontend/app.js:4866)
- UI-29: A search that finds nothing shows "Nobody from this client has attended a {{abbr}} event yet.", which is wrong for a search, with no Clear search. (inferred from the code: sessions/frontend/app.js:4874)
- UI-18: A failed load is written in `evtNotice`, not caught. (inferred from the code: sessions/frontend/app.js:4895)

### Evaluations tab

- UI-9: Each round's line carries four buttons (**Schedule review session**, **Resend**, **Expire**, **Record a decline**). The rule wants one main action and **Other Actions ▾**. (inferred from the code: sessions/frontend/app.js:4952)
- UI-18: Messages from the tab are written in `evlNotice`, not caught by the bridge: a round not ready for a review session (a refusal the member must act on), a failed resend, "Round 2 has a new link", "released". (inferred from the code: sessions/frontend/app.js:5587, app.js:4989, app.js:5562)
- UI-8: **Send Evaluation** with no areas available writes "No evaluation areas are available…" onto the page rather than in a pop-up. (inferred from the code: sessions/frontend/app.js:5672)
- UI-32: The Link column reads "Open until 2026-12-31"; Sent and Submitted are hand-formatted. Deferred by choice 26. (inferred from the code: sessions/frontend/app.js:5023, app.js:4928)
- UI-16: "Round 3 created: Marketing, Finance, Operations." joins the areas with commas. (inferred from the code: sessions/frontend/app.js:5713)

### Evaluation pop-ups (Send Evaluation, Expire, Record a decline, a row's answers, the review screen, Release, Review session)

- UI-18: The shell (`evlModal`) has an × in the corner and closes on a click outside. Deferred look by choice 8. (inferred from the code: sessions/frontend/index.html:690, app.js:5237)
- UI-18: On the review screen, closing with unsaved changes writes a warning at the top of the body, and a second Close discards. The rule wants "Discard your changes?" in the foot. Messages are written at the top of the body, not in the foot. (inferred from the code: sessions/frontend/app.js:5406, app.js:5333)
- UI-20: The review screen's foot has three gold buttons: **Save report**, **Approve** and **Release to client**. The rule allows one main action. Deferred by choice 4. (inferred from the code: sessions/frontend/app.js:5459)
- UI-27: The draft report is introduced as "Written by the AI service … (prompt-v3, rubric-v2)", showing internal version codes. (inferred from the code: sessions/frontend/app.js:5271, app.js:5383)
- UI-15: The client's answers and business profile arrive from the server as ready-made HTML (`answersHtml`, `profileHtml`). The rule wants answer views drawn from structured data. (inferred from the code: sessions/frontend/app.js:5296)
- UI-11: Release's due date for each action item is the browser's date box. (inferred from the code: sessions/frontend/app.js:5520)
- UI-16: Review session opens with "Approved: Marketing, Finance, Operations." in one comma line. (inferred from the code: sessions/frontend/app.js:5593)
- UI-29: A failed load inside the answers pop-up shows the server's raw words. (inferred from the code: sessions/frontend/app.js:5303)

### Action items (Evaluations tab)

- UI-18: A changed status is reported on the page ("… is Done.") and a failure in `evlItemsNotice`, not caught. (inferred from the code: sessions/frontend/app.js:5182)
- UI-32: Due shows `2026-12-31`. Deferred by choice 26. (inferred from the code: sessions/frontend/app.js:5167)

### Feedback tab and Send the mentoring feedback survey pop-up

- UI-18: The send pop-up is a real `<dialog>` with **Open the email** then **Cancel** rightmost, Escape cancels, no × and no click-outside close. Looked at; passes but for its look (choice 8). The panel itself is drawn by `frontend/shared/feedback.js`, not audited here. (inferred from the code: sessions/frontend/app.js:5051)

## Partner Management only (`/partnersessions/`)

### Referred Clients tab

- UI-31: The count reads "Showing 3 of 9", with no noun. (seen on screen; code: sessions/frontend/app.js:4691)
- UI-29: A search or filter that finds nothing shows "No referred clients.", which is wrong for a search, with no Clear search or Clear filters. (inferred from the code: sessions/frontend/index.html:200, app.js:4694)
- UI-9: The Assigned Mentor and Primary Contact cells are link-styled buttons that open a pop-up. (inferred from the code: sessions/frontend/app.js:4659)
- UI-32: Date Started and Last Contact show `2026-12-09`. Deferred by choice 26. (seen on screen; code: sessions/frontend/app.js:4703)

## Partner and Funder Management

### Add a partner / Add a funder pop-up (the list's quick add)

- UI-18: An × closes it and a click outside asks to discard. **Create** is the rightmost button with **Cancel** to its left; the rule wants Cancel rightmost. Discarding typing needs a second Cancel ("Discard this entry?") with a red line "You've typed something — Cancel again…", not a question in the foot. Its width is capped at 64rem, below the rule's 90% of the window. Deferred look by choice 8. (seen on screen; code: sessions/frontend/index.html:643, index.html:670, app.js:7057, sessions/frontend/styles.css:952)
- UI-28: Required fields carry an asterisk; the missing ones are listed in one comma line on Create ("Please complete: Company, Email"). (seen on screen; code: sessions/frontend/app.js:7110, app.js:7339)
- UI-7: A hint paragraph about reuse sits under the form. Not directly under the title, so it passes UI-7 in doubt. (inferred from the code: sessions/frontend/index.html:662)
- UI-18: The pop-up is about a third of the window wide, not about 90%, and it opens with the company list already dropped down over the Contact fields. (seen on screen)

### Events tab (partners and funders)

- UI-10: **Who attended** and **Who attended — all events** open a panel drawn on the page under the events grid, with its own Close, not a pop-up. (inferred from the code: sessions/frontend/index.html:324, app.js:5881)
- UI-16: The People and Events columns of Who attended join names with commas. (inferred from the code: sessions/frontend/app.js:5820)
- UI-18: Messages ("Nothing to copy yet — the list is still loading.", a failed load) are written in `speAttNotice` and `speNotice`, not caught. (inferred from the code: sessions/frontend/app.js:5936, app.js:5800)
- UI-27: "Who attended — all events" and the copy messages use dash asides. (inferred from the code: sessions/frontend/index.html:298, app.js:5936)

### Campaigns tab

- UI-32: Window shows `2026-01-01 – 2026-06-30`, the stored values. Deferred by choice 26. (seen on screen; code: sessions/frontend/app.js:5987)
- UI-18: A failed load is written in `spcNotice`, not caught. (inferred from the code: sessions/frontend/app.js:6017)

### History tab

- Drawn by `frontend/shared/history.js`; not audited here. Its place last in the tab bar matches UI-36. (inferred from the code: sessions/router.py:345)
- Seen on the partner record (Partner Manager). The History panel's raw date boxes, hand-made dates and outlined Clear filters are confirmed under Shared pieces 38, 39 and 41. UI-27: a row reads "System — nightly clean-up, partner and funder teams", an internal job's name with a dash. (seen on screen)
- UI-36: The partner record has ten tabs in one row (Overview to History), with Referred Clients and Campaigns before Communications; Overview, not Details, opens first. (seen on screen)
- UI-20: The Overview carries a third gold button, **Comment**, beside **+ Add session**. (seen on screen)
- On the Campaigns tab: UI-22: The count reads "1 row". The rule wants "1 campaign". (seen on screen)

## Funder Management only (`/sponsorsessions/`)

### Contributions tab

- UI-9: The contribution's name is a link-styled button that opens its editor. (inferred from the code: sessions/frontend/app.js:6170)
- UI-10: **Totals by period** opens a panel on the page above the grid, not a pop-up. (inferred from the code: sessions/frontend/index.html:389)
- UI-18: "Contribution saved." and a failed load are written in `ctbNotice`. Deferred for the success by choice 7; the failure is not caught. (inferred from the code: sessions/frontend/app.js:6410, app.js:6078)
- UI-32: Dates are hand-formatted with `toLocaleDateString("en-US")`, giving "Dec 9, 2026"; right format, wrong source. Acknowledgment shows "✓" or "—", not words. Deferred by choice 26. (inferred from the code: sessions/frontend/app.js:6056, app.js:6188)
- UI-25: A contribution has no View screen; its name opens the Edit pop-up. One failure for the contribution record. (inferred from the code: sessions/frontend/app.js:6170)

### New contribution / edit contribution pop-up

- UI-18: An × in the corner closes it and so does a click outside. The buttons sit in the body, not a fixed foot. Discarding typing needs a second Cancel, with a red line "You have unsaved changes — Cancel again to discard them". Its width is capped at 64rem. Deferred look by choice 8. (inferred from the code: sessions/frontend/index.html:554, app.js:6258, app.js:6420, sessions/frontend/styles.css:922)
- UI-11: Expected and Received dates are the browser's date box. (inferred from the code: sessions/frontend/app.js:6348)
- UI-28: Required fields carry an asterisk; the missing ones are listed in one comma line on Save. (inferred from the code: sessions/frontend/app.js:6329, app.js:6394)
- UI-32: A new contribution's default title starts with `2026-12-10 —`. (inferred from the code: sessions/frontend/app.js:6209)

### Grants tab

- UI-27: With the CRM build missing, the tab says "The Grant and Grant Deliverable entities haven't been created in EspoCRM. This tab starts working the moment they exist — nothing has to be deployed for that." That is internal language (entities, a product name, deploying). **+ Add grant** repeats it. (inferred from the code: sessions/frontend/index.html:437, app.js:6732)
- UI-9: The grant's name is a link-styled button. (inferred from the code: sessions/frontend/app.js:6570)
- UI-25: A grant has no View screen; **Open** and its name go to the Edit pop-up. One failure for the grant record. (inferred from the code: sessions/frontend/app.js:6593)
- UI-32: Period and Next report are hand-formatted. Deferred by choice 26. (inferred from the code: sessions/frontend/app.js:6549)

### New grant / edit grant pop-up, with its deliverables

- UI-18: An × closes it and a click outside asks to discard; discarding needs a second Cancel with a red line. The foot's order (**Save grant**, **Cancel** rightmost) is right. Deferred look by choice 8. (inferred from the code: sessions/frontend/index.html:582, app.js:6782, app.js:6951)
- UI-10: **+ Add deliverable** and a deliverable's **Edit** draw a form inside the grant pop-up under the deliverables grid, with its own Save and Cancel. Its messages go to a line inside the pop-up. (inferred from the code: sessions/frontend/app.js:6890)
- UI-7: The Deliverables heading is followed by "What {{abbr}} promised in return for this grant…". (inferred from the code: sessions/frontend/index.html:603)
- UI-11: The grant's dates (period, report due) and the deliverable's dates are the browser's date box. (inferred from the code: sessions/frontend/app.js:6635)
- UI-28: Required fields are listed in one comma line on Save. (inferred from the code: sessions/frontend/app.js:6787)
- UI-27: "Grant saved — add its deliverables below." uses a dash aside. (inferred from the code: sessions/frontend/app.js:6810)

## Client Administration (`/assignments/`)

### The engagement list (`/assignments/`)

- UI-18: Every message from the list stays as a coloured box on the page, where it is easily missed: "Select a mentor for … before clicking Assign", "Click an engagement row to select it…", the result of every Assign, Reassign and Repair, "Couldn't save notes", and every load failure. The rule wants a pop-up for each problem and the pressed button reading "Assigned ✓" for a plain success. The bridge misses this box because its class is `assign__notice is-error` with `role="status"`. (seen on screen; code: assignments/frontend/app.js:133, assignments/frontend/index.html:57)
- UI-18: A success that also carries a warning, such as "the assignment succeeded but 2 related records could not be reassigned", is shown in the same on-page box. The rule wants it in a pop-up, because the member must act on it. (inferred from the code: assignments/frontend/app.js:1942)
- UI-9: The toolbar shows three full-size buttons side by side, two of them gold (*Reassign Mentor*, *Review Mentors*) beside *Refresh*. The rule wants one main action and an **Other Actions ▾** button for the rest. Choice 4 defers "only one gold", so this is phase 6 work. (seen on screen; code: assignments/frontend/index.html:51)
- UI-8: *Repair assignment…* exists only in the right-click menu, so a member who never right-clicks never sees it. The rule wants every action visible as a button or in **Other Actions ▾**. (inferred from the code: assignments/frontend/app.js:2153)
- UI-34: The right-click menu cannot be opened from the keyboard, and once open its arrow keys do nothing. Repair assignment is therefore out of reach without a mouse. The rule wants every action usable by keyboard and menus driven by the arrow keys. (inferred from the code: assignments/frontend/app.js:395, assignments/frontend/app.js:2179)
- UI-10: Clicking a Notes cell turns the grid cell into an editor with its own Save and Cancel, drawn inside the grid. The rule wants every action to open a pop-up. (inferred from the code: assignments/frontend/app.js:599)
- UI-20: Each unassigned row carries a full-size gold *Assign* button, and the notes editor a gold *Save*. Buttons among the content should be compact and pale navy, never gold. (seen on screen; code: assignments/frontend/app.js:455, assignments/frontend/app.js:623)
- UI-8: The row's Assign check, "Select a mentor … from its dropdown", is answered on the page (see the first UI-18 line), not in a pop-up. (inferred from the code: assignments/frontend/app.js:462)
- UI-9: Each engagement's name is blue link-styled text that opens a pop-up rather than another page. The rule keeps link styling for real navigation. (seen on screen; code: assignments/frontend/styles.css:238)
- UI-27: The empty list reads "No submitted engagements awaiting assignment. 🎉". Emoji are banned, and the sentence is wrong when other statuses are selected in the filter. (inferred from the code: assignments/frontend/index.html:75, assignments/frontend/app.js:356)
- UI-27: A notes cell holding only a picture shows a camera emoji, "📷×2". The rule bans emoji; words such as "2 pictures" are wanted. (inferred from the code: assignments/frontend/app.js:584)
- UI-29: A search that finds nothing says "No engagements match your search." with no **Clear search** button, and does not say what was searched. (inferred from the code: assignments/frontend/app.js:355)
- UI-29: With every status unticked, the grid goes blank and the reason appears only in the on-page box. The rule wants the empty grid itself to say so and offer the way back. (inferred from the code: assignments/frontend/app.js:280)
- UI-29: When the list fails to load, the grid area is left blank and the box shows the server's raw words after "Couldn't load engagements:". The rule wants "This panel could not load." with **Try again**. (inferred from the code: assignments/frontend/app.js:268)
- UI-32: Dates are formatted by hand in this page's own code (Assigned Date, Last Contact Date, Created), and the grid's second line shows the raw "created 2026-11-12". The rule wants the shared formatting, `Nov 12, 2026`. (inferred from the code: assignments/frontend/app.js:416, assignments/frontend/app.js:1048)
- UI-32: Days Pending is centred, not right-aligned. The rule wants numbers right-aligned so the digits line up. (inferred from the code: assignments/frontend/styles.css:201)
- UI-32: Result messages count with "(s)": "3 contact(s)", "2 session(s)", "1 related record(s)". The rule wants "1 contact", "3 contacts". (inferred from the code: assignments/frontend/app.js:1931, assignments/frontend/app.js:2111)
- UI-16: A save names every changed field joined by commas ("Saved: Status, Meeting cadence, Focus areas."), and the reassignment warning joins the failed record types the same way. Three or more need one per line. (inferred from the code: assignments/frontend/app.js:1527, assignments/frontend/app.js:1944)
- UI-31: The grid has its own search box and status filter, not the shared grid's search. There is no chip per active filter, no **Clear filters**, and no "12 of 184 engagements" count. Choice 19 makes this phase 6 work. (inferred from the code: assignments/frontend/index.html:43)
- UI-27: Message text is broken by dashes as asides throughout, for example "has no mentor yet — use its Assign dropdown". The rule bans dash asides. (inferred from the code: assignments/frontend/app.js:2013)
- UI-29: A failed CRM call can reach the member as the server's raw technical error text, because the router appends the exception itself to the message. The rule wants plain words and a reference, never technical detail. (inferred from the code: assignments/router.py:108)
- UI-29: A member without the team sees "Your account is not authorized to use Client Administration (requires the Client Administration Team team)." It doubles "team", and it does not say who can grant access. The page also offers "Return to the sign-in page" to someone already signed in, where **Home** is wanted. (inferred from the code: assignments/router.py:70, assignments/frontend/index.html:36)
- UI-4: The access-message box is capped at 420 pixels wide. (inferred from the code: assignments/frontend/styles.css:62)
- UI-6: Status chips are all one navy pill whatever the status. When the screen is reworked, Active should read green, and waiting states amber, each with its words. (seen on screen; code: assignments/frontend/styles.css:144)
- Pass, in doubt: the toolbar's order (filter, then search, then buttons) matches UI-5, and the Notes column comes last, as UI-5 wants.
- UI-10: Each unassigned row carries its own mentor drop-down list and **Assign** button inside the grid. The rule wants Assign to open a pop-up. (seen on screen)
- UI-18: The on-page box pushes the grid down when it appears, so the row under the pointer moves. (seen on screen)
- UI-32: Each row's second line shows "created 2026-11-12", the raw date. (seen on screen)
- UI-35: At 1,000 and 700 pixels the grid keeps all nine columns in a short box that scrolls both ways, with Notes cut off and engagement names broken one word to a line. The rule wants the key columns kept and the rest behind a **Columns** choice. (seen on screen)

### The engagement pop-up (opens from an engagement's name, or `/assignments/?engagement=<id>`)

- UI-25: The engagement record has no designed View screen. Its read view is a contact table, then Focus Areas, Mentoring Needs, Engagement Notes, Internal Notes and the business picture, with no status chip and key facts header, no *Always shown* or *Shown when filled* marking, and no **Other Actions ▾**. Edit swaps the same pop-up's body for a form. (inferred from the code: assignments/frontend/index.html:185, assignments/frontend/app.js:1085)
- UI-18: It closes by an × in the corner and by a click on the dimmed page behind it. The rule wants only a button. (seen on screen; code: assignments/frontend/index.html:154, assignments/frontend/index.html:156, assignments/frontend/app.js:1218)
- UI-18: In view mode the foot holds only *Edit*; there is no Close button. (seen on screen; code: assignments/frontend/index.html:215)
- UI-18: In edit mode *Cancel* sits to the left of *Save changes*. The rule wants Cancel rightmost, in grey. Choice 8 defers the look until conversion. (inferred from the code: assignments/frontend/index.html:219)
- UI-18: "Discard your changes?" opens a second card stacked over this pop-up. The rule wants the question in this pop-up's foot, in place of its buttons. (inferred from the code: assignments/frontend/app.js:960, assignments/frontend/app.js:1487)
- UI-18: After a save, the same message appears twice, in the pop-up's foot and in the box on the page behind. The rule wants "Saved ✓" on the button, and any warning in the pop-up only. (inferred from the code: assignments/frontend/app.js:1537)
- UI-18: An open that fails closes the pop-up and puts the error in the on-page box, which the bridge does not catch. (inferred from the code: assignments/frontend/app.js:1210)
- UI-28: Required fields carry a bare " *" after the label rather than the word *Required*. (inferred from the code: assignments/frontend/app.js:1270)
- UI-28: There is no check as a field is left, no draft kept while typing, and a press of Save with nothing changed is answered as an error, "Nothing has changed yet.". (inferred from the code: assignments/frontend/app.js:1514)
- UI-28: Focus Areas shows every option as a wall of chips. The rule wants a list of more than about ten choices to have a box to type into that narrows it. (inferred from the code: assignments/frontend/app.js:1287)
- UI-24: Contact details put a bold navy label beside a lighter grey value, so the labels stand out more than the values. The rule wants a small muted label above a strong value. (seen on screen; code: assignments/frontend/styles.css:498)
- UI-24: Empty sections show "—" rather than "Not set" in pale italics. (seen on screen; code: assignments/frontend/app.js:1022, assignments/frontend/app.js:1134)
- UI-36: The tabs run Details, History, Business profile, Mentor match. History should be last, and the open tab is not part of the page's address. (seen on screen; code: assignments/frontend/index.html:168)
- UI-32: Created and the match's "Run …" time are formatted by this page's own code. (inferred from the code: assignments/frontend/app.js:1035)
- UI-6: The "Referred by" band is gold-tinted. Gold is reserved for the main action, and the band has no status meaning. (inferred from the code: assignments/frontend/styles.css:466)
- UI-16: Three or more referring partners are joined in one sentence, "A, B and C". (inferred from the code: assignments/frontend/app.js:1176)
- UI-34: Focus does not move into the pop-up when it opens, is not held inside it, and does not return to the engagement's name on close. (inferred from the code: assignments/frontend/app.js:1201)
- UI-34: Section headings and help lines use 12-pixel text, below the 13-pixel floor. (inferred from the code: assignments/frontend/styles.css:429)

### The Business profile tab (inside the engagement pop-up)

- UI-32: "Answered November 12, 2026." is formatted by this page's own code, with a long month. (inferred from the code: assignments/frontend/app.js:771)
- Pass, in doubt: answers follow UI-15 (grey question, dark answer in a tinted box, chips, pale "Not answered").

### The Mentor match tab (inside the engagement pop-up)

- UI-7: The advice line "Advice only: you choose the mentor and use Assign…" sits under the tab's title on every visit. (seen on screen; code: assignments/frontend/app.js:837)
- UI-18: Its status line ("Running the AI analysis…") and its failure message are written on the tab, not in a pop-up. Inside a pop-up this is allowed by choice 6, but the run's result is not shown on the button. (inferred from the code: assignments/frontend/app.js:939)
- UI-20: *Run AI analysis* is a full-size gold button among the content. (seen on screen; code: assignments/frontend/app.js:820)
- UI-32: "Last new client Nov 12, 2026" is formatted by this page's own code. (inferred from the code: assignments/frontend/app.js:892)
- UI-9: Each suggested mentor's name is blue link-styled text that opens a pop-up. (inferred from the code: assignments/frontend/app.js:863)

### Assign or Reassign a mentor (pop-up from the row's menu, the Reassign Mentor button, or the edit form's *Assign mentor…*)

- UI-18: A click on the dimmed page behind it closes it. (inferred from the code: assignments/frontend/app.js:2077)
- UI-18: *Cancel* sits to the left of *Assign*. Cancel should be rightmost and grey. Choice 8 defers the look. (inferred from the code: assignments/frontend/app.js:2091)
- UI-18: It is a 460-pixel card holding a form. The rule allows a compact size only for a sentence or two; a form pop-up should cover most of the window. (inferred from the code: assignments/frontend/styles.css:314)
- UI-9: "Browse the full mentor list…" is an underlined blue action styled as a link. (inferred from the code: assignments/frontend/app.js:2057, assignments/frontend/styles.css:653)
- UI-18: Choosing *Browse…* replaces this pop-up with the Available Mentors pop-up, and the mentor detail then stacks a third window over that one. The rule wants one pop-up at a time. (inferred from the code: assignments/frontend/app.js:2058)

### The confirmation pop-up (Assign, Reassign, Repair, Discard)

- UI-18: A click on the dimmed page behind it closes it. (inferred from the code: assignments/frontend/app.js:2223)
- UI-18: *Cancel* (or *Keep editing*) is on the left and the action on the right. Choice 9 wants *Keep editing* grey and rightmost; choice 8 defers the look. (inferred from the code: assignments/frontend/app.js:2225)
- UI-18: With no label passed, its action button reads a bare *Confirm*. (inferred from the code: assignments/frontend/app.js:2218)
- UI-18: Enter runs the focused main action even for *Discard changes*, because focus goes to that button. Choice 10 says Enter never runs a danger action. (inferred from the code: assignments/frontend/app.js:2227)

### Available Mentors (pop-up from *Review Mentors*, or *Browse the full mentor list…*)

- UI-18: It closes only by an × in the corner or a click on the dimmed page behind. There is no Close button at its foot. (seen on screen; code: assignments/frontend/index.html:82, assignments/frontend/index.html:84)
- UI-5: The toolbar puts the search box first and the four filters after it. The rule wants the filters first, then Search. (seen on screen; code: assignments/frontend/index.html:87)
- UI-34: The search box has no label or `aria-label`, only a placeholder. (inferred from the code: assignments/frontend/index.html:87)
- UI-29: "No mentors match the current filters." offers no **Clear filters** and does not name the filters. (inferred from the code: assignments/frontend/app.js:1687)
- UI-27: Column headings use shorthand: "CoMentors", "Assigned (30d)". (seen on screen; code: assignments/frontend/index.html:107)
- UI-31: Its filters show no chips under the toolbar and its count reads "Showing 12 of 40 mentors" rather than "12 of 40 mentors". Choice 19 defers the shared search. (seen on screen; code: assignments/frontend/app.js:1672)
- UI-32: Number columns are centred, not right-aligned, and Last Assigned is formatted by this page's own code. (inferred from the code: assignments/frontend/styles.css:601)
- UI-4 and UI-28: The Type column is so narrow that "Mentor" and "Member" break across two lines ("Ment / or"). (seen on screen)

### Mentor detail (pop-up from a mentor's name in Available Mentors or the Mentor match tab)

- UI-18: It closes only by an × or a click outside, and its foot holds only *Assign this mentor*, with no Close button. (seen on screen; code: assignments/frontend/index.html:129, assignments/frontend/index.html:141)
- UI-18: It stacks over the Available Mentors pop-up. (seen on screen; code: assignments/frontend/styles.css:611)
- UI-18: Its explanation when no engagement is in context, and its load error, are written in the foot and body; allowed inside a pop-up by choice 6. Pass, in doubt.
- UI-24 and UI-25: The body is the CRM's own detail layout, drawn by the shared renderer: label beside value, "—" for empty, every field shown. UI-25 names exactly this kind of pop-up as one to be replaced by a designed View screen. The mentor record's UI-25 failure is counted once, under Mentor Administration. (seen on screen; code: assignments/frontend/app.js:1836)
- UI-21: The header's facts (Active, CoMentors, Max…) use `<small>` labels, which the copy script does not recognise as labels (choice 23). (inferred from the code: assignments/frontend/app.js:1811)
- UI-34: The header facts' labels are 0.72rem, about 11.5 pixels. (inferred from the code: assignments/frontend/styles.css:625)
- UI-27: Labels are the CRM's own field names, such as "TermsAccepted", "Zoom Personal Mtg Link" and "Internal CRM Description". The rule wants the member's words. (seen on screen)
- UI-32: Dates come in three forms on one screen: "2025-11-12", "Thu, Dec 12, 2024, 1:22 AM" and "Dec 6, 2026". The rule wants one format. (seen on screen)

## Mentor Administration (`/mentoradmin/`)

### The mentor roster (`/mentoradmin/`)

- ~~UI-4: The whole application is capped at 1,480 pixels wide (`.ma` max-width). On a 4K monitor the page sits in a narrow column. (inferred from the code: mentoradmin/frontend/styles.css:6)~~ Struck: not seen; with the look switched on, the page fills the window (1,924 of 1,951 pixels).
- UI-30: The roster's toolbar keeps its own *Sign out* button. The shared header folds only the page's header, and this button sits in the list's toolbar, so the member sees Sign out twice. (seen on screen; code: mentoradmin/frontend/index.html:46)
- UI-8: *Email Setup* is hidden from anyone who is not a CRM administrator. The rule wants it shown, with a pop-up explaining why on click. (inferred from the code: mentoradmin/frontend/app.js:90)
- UI-9: The toolbar holds six full-size buttons (Login faults, Add a member, Update Mentor Status, Email Setup, Refresh, Sign out), two of them gold. The rule wants one main action and **Other Actions ▾**. (inferred from the code: mentoradmin/frontend/index.html:40)
- UI-5: The toolbar sits on a row of its own above the search box, and the search box comes before the three filters. The rule wants filters, then Search, then the buttons, on one line. (seen on screen; code: mentoradmin/frontend/index.html:38, mentoradmin/frontend/index.html:50)
- UI-34: The search box has no label or `aria-label`, only a placeholder. (inferred from the code: mentoradmin/frontend/index.html:50)
- UI-18: Load failures, the Update Mentor Status failure and "Could not load the editable-field definitions…" are written into an on-page box (`ma__notice is-error`, `role="status"`) that the bridge does not catch. (inferred from the code: mentoradmin/frontend/app.js:97, mentoradmin/frontend/index.html:56)
- UI-29: "Could not load the editable-field definitions…" ends with the server's raw words in brackets. (inferred from the code: mentoradmin/frontend/app.js:158)
- UI-29: "No mentors match." does not say what was searched and offers no **Clear search** or **Clear filters**. (inferred from the code: mentoradmin/frontend/index.html:73)
- UI-32: The Created column shows the raw "2026-11-12". (seen on screen; code: mentoradmin/frontend/app.js:269)
- UI-32: Number columns are centred, not right-aligned. (inferred from the code: mentoradmin/frontend/styles.css:40)
- UI-27: The "Record" column name and its values (Complete, Incomplete, Duplicate) do not say what is complete; "Assigned (30d)" is shorthand. (seen on screen; code: mentoradmin/frontend/index.html:61)
- UI-31: Search and filters are the page's own, with no chips and no **Clear filters**; the count reads "Showing 12 of 40 mentors". Choice 19 defers the shared search. (inferred from the code: mentoradmin/frontend/app.js:231)
- UI-6: Departed, Inactive, Suspended and Declined statuses are red. Red means overdue or at risk; a departed mentor is neither. (inferred from the code: mentoradmin/frontend/styles.css:56)
- UI-4: The access-message box is capped at 420 pixels wide. (inferred from the code: mentoradmin/frontend/styles.css:13)
- UI-29: The no-access message doubles "team" ("requires the Mentor Administration Team team") and does not say who grants access; the page offers "Return to the sign-in page". (inferred from the code: mentoradmin/router.py:79, mentoradmin/frontend/index.html:33)
- UI-29: A failed CRM call can show the member the server's raw technical error text. (inferred from the code: mentoradmin/router.py:120)
- ~~UI-8: With Mentor Admin signed in, only three toolbar buttons show (Update Mentor Status, Refresh, Sign out); Login faults, Add a member and Email Setup are hidden. (seen on screen)~~ Struck: ruled by question 2 (Doug, 12-10-26, option A): an action whose feature is switched off, or whose CRM field does not exist, is left out by design. Email Setup is the line above.
- UI-35: At 1,000 and 700 pixels the roster keeps all eleven columns: emails break every few letters, the Record chips break inside the word ("Comp / lete"), and the grid scrolls sideways. (seen on screen)

### A mentor's record (opened from a name in the roster, or `/mentoradmin/?mentor=<id>`)

- UI-25: The mentor record has no designed View screen. Opening a mentor shows a row of summary facts, then the edit form itself across tabs: the record is edited in place, never read. The rule wants a View screen built for reading and an Edit pop-up. This line also covers the CRM-layout mentor pop-up in Client Administration. (seen on screen; code: mentoradmin/frontend/app.js:278, mentoradmin/frontend/app.js:548)
- UI-28: The edit form is on the page, not in a pop-up. It marks no field *Required*, checks nothing as a field is left, and keeps no draft. (seen on screen; code: mentoradmin/frontend/app.js:1342)
- UI-11: Eight date fields are the browser's raw date box: Mentor pause start date, Mentor pause end date, Mentor start date, Background check date, Training completion date, Dues payment date, Dues renewal date, Departure date. The rule wants the shared date control. (seen on screen; code: mentoradmin/frontend/app.js:1467, mentoradmin/service.py:144)
- UI-28: Industry experience, Areas of expertise, Fluent languages and Permission teams are walls of checkboxes. A list of more than about ten choices needs a box to type into that narrows it. (inferred from the code: mentoradmin/frontend/app.js:1451)
- UI-36: There is no Details tab. The tabs are the field groups in the server's order (Profile, Contact, Status, Capacity, Expertise, Compliance, Departure, Bio), then Documents, Analytics, History, Feedback and Ambassador. History should be last, Documents and Analytics before it, and the open tab is not in the page's address (only `?tab=feedback` is read). (seen on screen; code: mentoradmin/frontend/app.js:553, mentoradmin/frontend/app.js:597)
- UI-30: *← Back to list* does not name where it returns ("← Back to Mentors"). The record is drawn in the same page without changing the address, so the browser's Back and a reload lose it, and the list comes back scrolled to the top. (seen on screen; code: mentoradmin/frontend/index.html:80, mentoradmin/frontend/app.js:294)
- UI-30: The browser tab's title stays "… — Mentor Administration" while a mentor is open. The rule wants the record's name first. (inferred from the code: mentoradmin/frontend/app.js:286)
- UI-18: "Saved.", "Saved, with a note…", "Document uploaded.", "Document archived." and save failures go into an on-page box the bridge does not catch. Choice 7 defers success-on-the-button; the failures and warnings are not deferred. (inferred from the code: mentoradmin/frontend/app.js:1736, mentoradmin/frontend/app.js:1745)
- UI-20: Completeness is a chip (Complete, Incomplete) that is also a button opening a pop-up. The rule says a button is never confused with a chip. (inferred from the code: mentoradmin/frontend/app.js:327)
- UI-24: Summary facts are centred under 11-pixel upper-case labels, and an empty fact is left out rather than shown as "Not set". (seen on screen; code: mentoradmin/frontend/styles.css:64, mentoradmin/frontend/app.js:299)
- UI-34: Summary labels are 11 pixels, below the 13-pixel floor. (inferred from the code: mentoradmin/frontend/styles.css:66)
- UI-14: The summary's email uses the compose link, with a `mailto:` only if the compose script failed to load. Pass, in doubt.
- UI-12: The rich-text fields fall back to a home-made `contenteditable` editor with its own toolbar if the shared editor fails to load. The rule says a page never builds its own. (inferred from the code: mentoradmin/frontend/app.js:1400)
- UI-24: Field labels repeat the record's name: "Mentor pause start date", "Mentor start date". (seen on screen; code: mentoradmin/service.py:144)
- UI-13: The address takes a pasted address (address-paste attached). Pass.
- UI-36: The record has twelve tabs in one row and no **More ▾**. The rule wants the rest under More ▾ past about eight. (seen on screen)
- UI-27: The Status tab names the product: "Assign this mentor's login to one or more EspoCRM Permission Teams.", then "Team assignment isn't configured on this server." The rule wants no product, system or setting names. (seen on screen)
- UI-32: The summary's phone reads "(216)-555-0142" (Shared pieces 37). (seen on screen)
- Not checked: Update Mentor Status, the Documents tab's pop-ups, Save and Discard, because each may change a record.

### The Status tab's Permission teams (inside a mentor's record)

- UI-7: The heading is followed by a purpose line, "Assign this mentor's login to one or more EspoCRM Permission Teams.". (seen on screen; code: mentoradmin/frontend/app.js:1237)
- UI-27: "EspoCRM" is an internal product name in screen text, here and in "No Permission Teams are defined in EspoCRM.". (inferred from the code: mentoradmin/frontend/app.js:1292)
- UI-8: *Save teams* is hidden until the teams load and whenever team assignment is unavailable. (inferred from the code: mentoradmin/frontend/app.js:1243, mentoradmin/frontend/app.js:1277)
- UI-18: "Teams updated.", the not-yet-Active warning and failures go into an on-page box the bridge does not catch. (inferred from the code: mentoradmin/frontend/app.js:1306, mentoradmin/frontend/app.js:1338)
- UI-20: *Save teams* is gold among the content. (inferred from the code: mentoradmin/frontend/app.js:1243)

### The Documents tab (inside a mentor's record)

- UI-10: Choosing a file draws a Type, Upload and Cancel strip above the grid. The rule wants a pop-up. (inferred from the code: mentoradmin/frontend/app.js:854)
- UI-10: Archive and Restore confirm by turning the button into "Really archive?" for four seconds. The rule wants a confirmation pop-up. (inferred from the code: mentoradmin/frontend/app.js:1022)
- UI-9: Each row carries four buttons (View, Download, Open in Drive, Archive). The rule wants the main one and **Other Actions ▾**. (inferred from the code: mentoradmin/frontend/app.js:985)
- UI-32: The Uploaded column is formatted by this page's own code and joins date and time with a dash. (inferred from the code: mentoradmin/frontend/app.js:911)
- UI-27: "⬆ Upload document…" carries a symbol, and "No documents yet — use Upload document…" a dash aside. (inferred from the code: mentoradmin/frontend/app.js:847, mentoradmin/frontend/app.js:962)
- UI-33: The upload uses XMLHttpRequest, which the shared sign-in renewal does not watch. A sign-in that ended sends the member to the portal page. (inferred from the code: mentoradmin/frontend/app.js:1168, mentoradmin/frontend/app.js:1214)
- Pass, in doubt: upload failures in `.form-error` are caught by the bridge.

### The document viewer (pop-up from a document's *View*)

- UI-18: A click on the dimmed page behind closes it; Escape does nothing; Close sits in the header, not at the foot. (inferred from the code: mentoradmin/frontend/app.js:1135, mentoradmin/frontend/app.js:1162)
- UI-4: It is capped at 90rem wide, short of 90% on a 4K monitor. (inferred from the code: mentoradmin/frontend/styles.css:255)

### The Analytics tab (inside a mentor's record)

- UI-29: A failure shows the server's raw words as the tab's only content, with no **Try again**. (inferred from the code: mentoradmin/frontend/app.js:820)

### The Ambassador tab (inside a mentor's record)

- UI-29: A failure shows "The ambassador activity could not be read:" and the raw error, with no **Try again**. (inferred from the code: mentoradmin/frontend/app.js:683)
- UI-27: "The CRM does not have the Ambassador Activity record type yet." speaks of record types. (inferred from the code: mentoradmin/frontend/app.js:661)
- UI-32: The Date column shows the raw stored date. (inferred from the code: mentoradmin/frontend/app.js:674)

### Send a feedback survey (pop-up from the Feedback tab)

- UI-18: The action button reads a bare *Send*; *Send survey* says what it does. Order (Send, then Cancel rightmost) passes. (inferred from the code: mentoradmin/frontend/app.js:734)

### Data completeness (pop-up from the completeness chip)

- UI-18: Its only button, *Close*, is gold. Close should be the grey button. A click outside closes it. (inferred from the code: mentoradmin/frontend/app.js:363, mentoradmin/frontend/app.js:367)

### This record is still incomplete (pop-up on Save)

- UI-18: *Cancel* is left of *Save anyway*, and a click outside closes it. (inferred from the code: mentoradmin/frontend/app.js:1645, mentoradmin/frontend/app.js:1647)

### Discard unsaved changes? (pop-up on *← Back to list*)

- UI-18: *Keep editing* is left of *Discard changes*. Choice 9 wants *Keep editing* grey and rightmost. A click outside closes it. (inferred from the code: mentoradmin/frontend/app.js:1685)

### Add a member (pop-up from *Add a member*)

*Removed 12-14-26 (Doug: every member joins through the registration form): the button and this pop-up no longer exist, so the three lines below need no work.*

- UI-18: *Cancel* is leftmost, then *Open that profile*, then *Add the member*. Cancel should be rightmost. (inferred from the code: mentoradmin/frontend/app.js:1619)
- UI-28: Escape closes it at once, losing what was typed, with no "Discard your changes?". (inferred from the code: mentoradmin/frontend/app.js:1583)
- UI-8: *Open that profile* is hidden until the address is found on another profile. (inferred from the code: mentoradmin/frontend/app.js:1578)
- UI-18: It is a 460-pixel card holding a form. (inferred from the code: mentoradmin/frontend/styles.css:88)
- UI-28: "Phone (optional)" marks optional fields in words while the required ones carry nothing. The rule marks *Required* and leaves optional unmarked. (inferred from the code: mentoradmin/frontend/app.js:1565)

### Setting up the mentor's email account or login (pop-up after a save)

- UI-18: Its only button, gold, reads "Working…" and is disabled until the steps end; Escape does nothing until then. Allowed as "in flight". Pass, in doubt.
- UI-27: Steps are marked with emoji, "⏳". (inferred from the code: mentoradmin/frontend/app.js:1750)

### Mentor status check (pop-up from *Update Mentor Status*)

- UI-18: It is capped at 960 pixels wide, its only button *Close* is gold, and a click outside closes it. (inferred from the code: mentoradmin/frontend/styles.css:211, mentoradmin/frontend/app.js:511)
- UI-3: The intro names a chapter's mailbox domain, "does the @cbmentors.org mailbox exist". (inferred from the code: mentoradmin/frontend/app.js:455)
- UI-16: Mentors with no email account are joined by commas in one sentence. (inferred from the code: mentoradmin/frontend/app.js:477)
- UI-32: "Checked 12 mentor(s)" and "3 accepted mentor(s)". (inferred from the code: mentoradmin/frontend/app.js:454)
- UI-29: A failed row shows "check failed:" and the raw error. (inferred from the code: mentoradmin/frontend/app.js:403)

### Login faults (`/mentoradmin/?faults=1`)

- UI-7: A four-sentence explanation sits under the page title. (inferred from the code: mentoradmin/frontend/index.html:101)
- UI-10: *Acknowledge* turns the grid cell into a note box with its own buttons. The rule wants a pop-up. (inferred from the code: mentoradmin/frontend/app.js:2007)
- UI-6: The "New" tag is red. New is navy (information) in the fixed meanings. (inferred from the code: mentoradmin/frontend/styles.css:275)
- UI-5: "What is wrong", a long sentence, is the second column, not the last. (inferred from the code: mentoradmin/frontend/index.html:111)
- UI-16: Several mentors on one fault are joined by commas. (inferred from the code: mentoradmin/frontend/app.js:1978)
- UI-32: First found and the acknowledgement date are formatted by this page's own code. (inferred from the code: mentoradmin/frontend/app.js:1936)
- UI-18: A load failure goes into the on-page box the bridge misses. (inferred from the code: mentoradmin/frontend/app.js:1961)

### Email account setup (from *Email Setup*, administrators only)

- UI-17: Setting up the Google connection is a form beside an eleven-step guide, not a wizard of one step at a time, each checked before the next. (inferred from the code: mentoradmin/frontend/index.html:134)
- UI-3: The help text and placeholders name one chapter's domain: "@cbmentors.org mailboxes", "admin@cbmentors.org", "allmembers@cbmentors.org", "cbm-mentor-mailboxes". Another chapter's administrator sees Cleveland's domain. (inferred from the code: mentoradmin/frontend/index.html:128, mentoradmin/frontend/index.html:142, mentoradmin/frontend/index.html:152)
- UI-7: A paragraph explaining the page sits under its title. (inferred from the code: mentoradmin/frontend/index.html:126)
- UI-18: "Saved.", "Testing the connection…", the test's result and failures go into the on-page box the bridge misses. (inferred from the code: mentoradmin/frontend/app.js:1899, mentoradmin/frontend/app.js:1912)
- UI-32: "last updated 2026-11-12" is the raw date. (inferred from the code: mentoradmin/frontend/app.js:1877)
- UI-34: The scope strings are 11-pixel text. (inferred from the code: mentoradmin/frontend/styles.css:142)
- UI-21: The page's own copy buttons ("⧉") write their own clipboard code; the rule wants one shared script. (inferred from the code: mentoradmin/frontend/app.js:134)

## My Mentor Profile (`/mentorprofile/`)

Only failures not already in the phase 6 findings file.

### The profile page (`/mentorprofile/`)

- UI-11: *Pause start* and *Pause end* are the browser's raw date box too, not only Birthday. (seen on screen; code: mentorprofile/service.py:118, mentorprofile/frontend/app.js:414)
- UI-18: Every message, including "Please complete: …", "That image is too large…", photo failures, save failures and "The preview could not be drawn: …", goes into an on-page box (`mp__notice is-error`, `role="status"`) that the bridge does not catch. (inferred from the code: mentorprofile/frontend/app.js:84, mentorprofile/frontend/index.html:36)
- UI-18: "Nothing to save — you haven't changed anything." is shown as a success box rather than a pop-up or a note on the button. (inferred from the code: mentorprofile/frontend/app.js:506)
- UI-16: Missing required fields are joined by commas, "Please complete: First name, Last name, Email.". (inferred from the code: mentorprofile/frontend/app.js:502)
- UI-8: *Remove photo* is hidden when there is no photo. (inferred from the code: mentorprofile/frontend/app.js:539, mentorprofile/frontend/app.js:559)
- UI-3: The preview's note names one chapter's website, "An exact rendering of your page on clevelandbusinessmentors.org". A Boston mentor reads Cleveland's address. (seen on screen; code: mentorprofile/frontend/index.html:46)
- UI-3: With the shared preview off, the copied website page carries Cleveland's links and "help@cbmentors.org" as a `mailto:`. (inferred from the code: mentorprofile/frontend/index.html:73, mentorprofile/frontend/index.html:147)
- UI-7: "Website preview" is followed by a purpose line. (seen on screen; code: mentorprofile/frontend/index.html:46)
- UI-34: The drag bar between the form and the preview has `role="separator"` but cannot take focus or be moved by the keyboard, and a double-click does not restore it. (inferred from the code: mentorprofile/frontend/index.html:41, mentorprofile/frontend/app.js:773)
- UI-34: Hints and the photo's help line are 12-pixel text. (inferred from the code: mentorprofile/frontend/styles.css:97, mentorprofile/frontend/styles.css:301)
- UI-29: When the server does not answer at load, the page says so but offers no **Try again** or **Home**. The no-access message doubles "team". (inferred from the code: mentorprofile/frontend/app.js:81, mentorprofile/router.py:62)
- UI-29: A failed CRM call can show the member the server's raw technical error text. (inferred from the code: mentorprofile/router.py:97)
- UI-4: The message box shown when no profile is found is capped at 560 pixels. (inferred from the code: mentorprofile/frontend/styles.css:19)
- UI-12: Rich-text fields fall back to a home-made `contenteditable` editor if the shared editor fails to load. (inferred from the code: mentorprofile/frontend/app.js:345)
- UI-27: Messages use dash asides: "That image is too large — please use one under 5 MB.". (inferred from the code: mentorprofile/frontend/app.js:577)
- UI-13: The address takes a pasted address. Pass.
- UI-28: The phone number shows as stored, "+12165550142". The rule wants it tidied to "(216) 555-0142". (seen on screen)
- UI-30, in doubt: The page's top-left button reads "← Back to Client Management" when the page was not opened from Client Management. The rule wants Back to name where it returns, and an application opened from the home page to carry Home only. (seen on screen)
- UI-27: The Personal interests help line reads "Hobbies, family, what you enjoy outside work — this is shown to fellow BMA members…", an aside set off with a dash. (seen on screen)

### The Email signature section (on the profile page)

- UI-18: "Signature saved.", "Couldn't save the signature." and "Couldn't load your saved signature." are written beside the button in small grey text, which the bridge does not catch. Failures need a pop-up; the success belongs on the button. (inferred from the code: mentorprofile/frontend/app.js:171, mentorprofile/frontend/app.js:184, mentorprofile/frontend/app.js:187)
- UI-20: *Save signature* is a second gold button on a page whose main action is *Save changes*. (seen on screen; code: mentorprofile/frontend/app.js:152)
- UI-7: A help line sits under the heading. It is useful text; listed because the rule allows none. (seen on screen; code: mentorprofile/frontend/app.js:130)

## Workspace Directories (`/directory/`)

### Every directory page (grid, Contact, Company, Mentor)

- UI-29: a page that cannot open (no access, server down) shows only its error line and a "Return to the sign-in page" link. With the pop-ups switch on, the bridge moves the line into a pop-up and hides it, so the page left behind is blank but for that link. The rule wants, in place of the page, what happened, **Try again**, **Home** and a reference to copy. (inferred from the code: directory/frontend/index.html:30-33, record.html:32-35, mentor.html:28-31; app.js:47-52)
- UI-29: the refusal for a member outside the team reads "Your account is not authorized to use the Companies directory (requires the Mentor Team team)." The team's name already ends in "Team", so the sentence doubles the word. The rule wants "Workspace Directories are for the Mentor Team. Ask a staff administrator if you need it." (inferred from the code: directory/router.py:62-68)
- UI-29: when the CRM fails for another reason, the member sees the CRM's own error text after a colon, such as "Could not load the directory: <technical text>". The rule wants plain words and never technical detail. (inferred from the code: directory/router.py:94)
- UI-29: a record that is gone reads "Record not found." or "Contact not found.", and a hidden one gets other words. The rule wants one sentence for both: "This record does not exist or you do not have access to it.", with a button back to the list. (inferred from the code: directory/router.py:154, 255, 271)
- UI-27: a refusal names the missing CRM grant in the CRM's own terms ("your CRM role is missing …"), which can carry an internal record type name. The rule wants the member's words. (inferred from the code: directory/router.py:83-92)
- UI-33: when the sign-in has ended, each page sends the member away to the sign-in page (`location.href = "/?next=…"`). The rule wants the sign-in pop-up over the page, with nothing lost. (inferred from the code: directory/frontend/app.js:48, record.js:106-108, mentor.js:44-47)
- UI-36 / UI-30: the browser tab's title reads "CBM — Jane Doe" on a Contact and "Cleveland Business Mentors — Jane Doe" on a Mentor: organisation first, application never. The rule wants the record, then the application: "Jane Doe · Contacts". The Company record does this only with the pilot switch on. (inferred from the code: directory/frontend/record.js:1831, mentor.js:132)
- UI-34: several labels and chips are drawn below 13 pixels at the Standard size: pills in detail panels (0.8rem), the Communications tags and chips (0.78rem), the conversation pop-up's kind line (0.8rem), and on the Mentor page the chips (12.5px), the small headings (12.5px) and the personal labels (11.5px). (inferred from the code: directory/frontend/styles.css:97, record.css:46-57 and 61, mentor.css:64, 148, 203)

### Each directory grid — Companies, Contacts, Mentors, Partners (`/directory/<kind>/`)

- UI-22: the grid pages with **‹ Prev** and **Next ›** buttons, 50 rows at a time, and says "This is the first page." on a click that cannot go further. The rule wants one list that scrolls, with the rest streaming in. Choice 19 makes whole-list loading opt-in per grid at conversion, so this is phase 6 work. (seen on screen; code: directory/frontend/index.html:61-65, app.js:518-519)
- UI-22 / UI-31: the footer reads "Showing 1–50 of 184", and an empty result reads "No records". The rule wants "184 companies", and "12 of 184 companies" while a search or filter is on. (inferred from the code: directory/frontend/app.js:190-192)
- UI-31: on Companies, Contacts and Partners the search box searches the name only; Mentors alone search the whole record. The rule wants one box that searches every column the grid shows. (inferred from the code: directory/config.py:27-32, 84-130)
- UI-31: an active filter shows no chip under the toolbar and there is no **Clear filters**. (inferred from the code: directory/frontend/app.js:472-497)
- UI-29: a search or filter that finds nothing shows "No records" in the footer and an empty grid. The rule wants "No companies match "Smith" with Company type: Client." with **Clear search** and **Clear filters**. (inferred from the code: directory/frontend/app.js:192)
- UI-29 / UI-18: a grid that fails to load writes the raw error into the small notice line above the grid for six seconds. The rule wants "This panel could not load." with **Try again**. The notice line is a `role="status"` paragraph, so the bridge (choice 5) does not catch it. (inferred from the code: directory/frontend/app.js:54-59, 233; index.html:51)
- UI-18: **View** or **Edit** with no row chosen writes "Select a record first, then click View." into that same notice line, not a pop-up. The bridge does not catch it. (inferred from the code: directory/frontend/app.js:515-516)
- UI-18: **Edit** on a record the member may not change writes "You can only edit records you own — ask CBM staff if you need access." into the notice line; on Mentors, "You can only edit your own profile here." The rule wants a message pop-up. Not caught by the bridge. (inferred from the code: directory/frontend/app.js:383, 386)
- UI-18: "This CRM sorts the directory by one column at a time…" and "Saved." are written into the notice line. Choice 7 holds status lines until conversion; "Saved." becomes "Saved ✓" on the button then. (inferred from the code: directory/frontend/app.js:224, 455)
- UI-25: on every kind, **View** and a double-click open the CRM-layout pop-up, not a designed View screen. On Companies this is so even with the pilot on: the grid's View and Edit bypass the designed View screen and the shared Edit pop-up, which only the record page uses. (seen on screen; code: directory/frontend/app.js:185, 289-301, 377-439)
- UI-25: Partners have no record page and no designed View screen at all; the name opens the CRM-layout pop-up. Listed once for the Partner record type. (inferred from the code: directory/config.py:123-130, app.js:172-178)
- UI-9: on Partners the name is a link (`href="#"`) that opens a pop-up, an action styled as a link. (inferred from the code: directory/frontend/app.js:172-178)
- UI-5: the preview pane's divider is the page's own drag handle, not `frontend/shared/splitpane.js`: it works by mouse only, has no keyboard control, no double-click reset and is not remembered. (inferred from the code: directory/frontend/index.html:67, app.js:500-509)
- UI-34: that divider has no spoken name and cannot be reached by keyboard. (inferred from the code: directory/frontend/index.html:67)
- UI-25 / UI-24: the preview pane draws the CRM's own detail layout, with labels beside their values in a two-column list and empty fields left out. The rule wants labels above strong values and the designed View screen. (seen on screen; code: directory/frontend/app.js:245-255, frontend/shared/detail-render.js:54-68, styles.css:117-119)
- UI-29: a preview that fails to load shows the raw error text in grey italics. (inferred from the code: directory/frontend/app.js:254)
- UI-16: a multi-choice value in a grid cell is joined with commas ("Retail, Food service, Manufacturing"). (inferred from the code: directory/frontend/app.js:69)
- UI-32: a date cell shows the CRM's raw `2026-12-09`, and a date-and-time cell is hand-formatted with `toLocaleString`. The rule wants `Dec 9, 2026` from the shared functions. Choice 26 holds this until conversion. (inferred from the code: directory/frontend/app.js:73-74, frontend/shared/detail-render.js:15-22)
- UI-35: the grid and its preview pane never stack in a narrow window; there is no rule below 700 pixels. (inferred from the code: directory/frontend/styles.css:75-112)
- UI-6: the preview's section headings are small upper-case navy labels with a rule under them, not panels with the navy head band. (seen on screen; code: directory/frontend/styles.css:115-116)
- Pass in doubt, UI-5: the toolbar order is filters, then Search, then View and Edit, as ruled. The search box's 34rem limit and each filter's 16rem limit are on controls, not on a page or panel, so UI-4 is not broken.
- UI-30: The grid carries a second way back, a small "« Workspace" link under the header at the right, besides **← Back to …** at the top left. The rule wants one Back, at the top left. (seen on screen)
- UI-18: The View pop-up from the grid is a medium card with a corner ×, not about 90% of the window, and has no Close at its foot. (seen on screen)

### The grid's detail pop-up, view mode (opened by View or a double-click)

- UI-18: closed by an × in its corner and by a click outside it; in view mode there is no **Close** button at all. (inferred from the code: directory/frontend/index.html:86, app.js:520, 523)
- UI-18 / UI-9: **Edit** sits in the pop-up's header, not in the foot to the left of Close. (inferred from the code: directory/frontend/index.html:84-87)
- UI-18: the pop-up is at most 64rem wide, not about 90% of the window. Choice 8 keeps the look until conversion. (inferred from the code: directory/frontend/styles.css:125)
- UI-34: the pop-up is a hand-built `div`: the keyboard is not moved into it, can wander behind it, and is not returned to the opening button. (inferred from the code: directory/frontend/app.js:260)
- UI-24 / UI-25: it draws the CRM's own layout, labels beside values, with no Always shown or Shown when filled marking. (inferred from the code: directory/frontend/app.js:294)
- UI-9: on a Company, the contacts' names in **Company Contacts** are links (`href="#"`) that open another pop-up. (inferred from the code: directory/frontend/app.js:277-278)

### The nested contact pop-up (a contact's name inside the Company pop-up)

- UI-18: a second pop-up is stacked on the first; the rule allows one pop-up at a time. (inferred from the code: directory/frontend/index.html:99-107, styles.css:158)
- UI-18: closed only by an × and by a click outside; it has no foot and no **Close** button. (inferred from the code: directory/frontend/index.html:103, app.js:524-525)
- UI-29: a failed load shows the raw error text. (inferred from the code: directory/frontend/app.js:312)

### The grid's Edit pop-up (Contacts and Companies, from Edit)

- UI-18: the foot reads **Cancel** then **Save changes**: Cancel is on the left. The rule wants Cancel rightmost. The × and the click-outside close stay. (inferred from the code: directory/frontend/index.html:90-94, app.js:520-523)
- UI-28 / UI-18: Cancel, the × and a click outside close it at once, throwing away typing with no "Discard your changes?". (inferred from the code: directory/frontend/app.js:261, 520-523)
- UI-11: a date field is the browser's raw date box and a date-and-time field is a raw `datetime-local`. The rule wants `CBMDateTime`. (inferred from the code: directory/frontend/app.js:350-351)
- UI-28: no "Required" after required labels, no check when a field is left, no tidying, and no drafts. (inferred from the code: directory/frontend/app.js:315-356, 441-459)
- UI-28: a multi-choice field is a wall of checkboxes, and a single-choice field with many options is a plain drop-down with no box to type into. (inferred from the code: directory/frontend/app.js:321-336)
- UI-28: after **Save** the pop-up closes and the grid reloads, but the changed fields are not shown highlighted. (inferred from the code: directory/frontend/app.js:453-457)
- Pass in doubt, UI-13: the address paste-parser is wired on this pop-up and its script is loaded on the grid page. UI-12: rich text uses `CBMRichText`.

### Contact record (`/directory/contacts/record/{id}`)

- UI-25: the Contact has no designed View screen; the first tab draws the CRM's own detail layout. Listed once for the Contact record type. (seen on screen; code: directory/frontend/record.js:345-351)
- UI-25 / UI-8: the record page offers no **Edit** at all; a Contact is edited only from the grid's pop-up. (seen on screen; code: directory/frontend/record.html:43-58)
- UI-24: labels sit beside their values, and empty fields vanish rather than read "Not set". (seen on screen; code: frontend/shared/detail-render.js:54-68, directory/frontend/styles.css:117-119)
- UI-36: the first tab is named **Overview**, not **Details**, and the open tab is not part of the address, so a reload or a link always lands on Overview. (inferred from the code: directory/frontend/record.html:51, record.js:1835-1846)
- UI-36, restated by question 19 (Doug, 12-10-26, option B: Events is related records, after Communications, so that part of the order passes): the tab bar does not stay visible while a tab scrolls, and only Communications shows a count, as "Communications (2)". (inferred from the code: directory/frontend/record.html:50-56, record.css:9, record.js:725-730)
- ~~UI-8: **Other actions ▾** is hidden from anyone outside Marketing Management, because its one item, **New code**, depends on that permission. The rule wants the menu and the item shown, with a pop-up explaining why on click. (inferred from the code: directory/frontend/record.js:455-472, router.py:127-128)~~ Struck: ruled by question 3 (Doug, 12-10-26, with question 2): a menu with no item the member may use is left out by design.
- UI-34: the **Other actions ▾** menu does not move by arrow keys, and its items remove the focus outline (`outline: none`). (inferred from the code: directory/frontend/record.js:469-490, record.css:170)
- UI-27: when the record is open in another tab, the page reads "This record is already open in another browser tab — use that tab, or close it and [reload here]." A dash aside, and a button whose name is a lower-case sentence fragment. (inferred from the code: directory/frontend/record.html:38-41)
- UI-18 / UI-29: the Events tab writes a failed load into a `role="status"` notice on the page; the bridge does not catch it. The rule wants "This panel could not load." with **Try again**. (inferred from the code: directory/frontend/record.js:285-289, record.html:67)
- UI-32: in the Events tab the Minutes column is not right-aligned, and an empty cell shows "—". (inferred from the code: directory/frontend/record.js:266-280)
- UI-29: the Analytics tab shows a failed load as raw error text in a grey line. (inferred from the code: directory/frontend/record.js:338-341)
- UI-9: the Analytics tab's **↻ Refresh** and the Communications tab's buttons sit on the left. The rule wants actions on the right. (seen on screen; code: directory/frontend/record.css:26, record.html:108-120)
- UI-9: the Communications tab shows three buttons side by side (**✉ Compose**, **Add emails…**, **Refresh**). The rule wants one main button and the rest under **Other Actions ▾**. (seen on screen; code: directory/frontend/record.html:116-120)
- UI-18: with the email integration off, **Compose** and **Add emails…** write "The email integration isn't enabled on this deployment." into the page's notice line, not a pop-up. The bridge does not catch it. (seen on screen; code: directory/frontend/record.js:1792-1799)
- UI-8: with the email integration off, **Refresh** does nothing and says nothing. (inferred from the code: directory/frontend/record.js:1800-1802)
- UI-18: "Email sent." and "Email sent and recorded in the CRM." are written into the page's notice line after the pop-up closes. Choice 7 holds status lines until conversion. (inferred from the code: directory/frontend/record.js:1712-1716, 1748)
- UI-27: the delivery-failed chip reads "✕ delivery failed" in lower case, its tooltip "the last email did NOT reach the recipient" shouts in capitals with a dash aside, and the awaiting chip's tooltip says "the ball is in your court". (inferred from the code: directory/frontend/record.js:699-705)
- UI-2: the composer's message box sets its height from `window.innerHeight`, a window measure that the text-size zoom does not scale. (inferred from the code: directory/frontend/record.js:773)
- UI-3: the "no mailbox" notice builds the chapter's acronym once, when the application starts (`abbr()` in the router factory). A change at System Settings does not reach it until a restart. The rule wants `branding.render_text()` or a read per request. (inferred from the code: directory/comms_router.py:111-115)
- UI-29: several Communications errors pass the CRM's or the mailbox's own exception text straight to the member (`detail=str(exc)`). (inferred from the code: directory/comms_router.py:105, 185, 333, 358, 360)
- UI-30: The browser tab reads "BMA — Dana Okoro". The rule wants the record, then the application: "Dana Okoro · Workspace Directories". (seen on screen)
- UI-27: With the email integration off, the Communications tab reads "The email integration isn't enabled on this deployment, so conversations can't be shown here.", with internal words ("integration", "deployment"). (seen on screen)

### Conversation pop-up (a row in the Contact's Communications tab)

- UI-18: closed by an × and by a click outside. (inferred from the code: directory/frontend/record.html:145, record.js:1803-1804)
- UI-18: **Not related — remove** asks for confirmation by changing its own label to "Really remove from this contact?". The rule wants the question in the pop-up's foot, in place of the buttons, with its own named buttons. (inferred from the code: directory/frontend/record.js:1033-1037)
- UI-18 / UI-29: a failed remove writes the raw error text onto the button itself. (inferred from the code: directory/frontend/record.js:1043-1046)
- UI-27: the button name "Not related — remove" carries a dash aside. (inferred from the code: directory/frontend/record.js:1034)
- UI-34: a hand-built pop-up: the keyboard is not moved into it nor held there. (inferred from the code: directory/frontend/record.js:733-739)
- Pass in doubt, UI-18: **Close** is rightmost and the actions are to its left.

### View original (from a message in the conversation pop-up)

- UI-18: the foot holds only **← Back to conversation**; there is no **Close** or **Cancel**, and the × is the only other way out. (inferred from the code: directory/frontend/record.js:994-997)
- UI-16: the attachments are one line joined by commas ("Attachments: a.pdf (2 MB), b.docx, c.png"). (inferred from the code: directory/frontend/record.js:1016-1021)
- UI-29: a failed load shows the raw error text. (inferred from the code: directory/frontend/record.js:1000-1002)

### Add emails pop-up (from Add emails… on the Communications tab)

- UI-8: **Search** with an empty box does nothing and says nothing. (inferred from the code: directory/frontend/record.js:1063)
- UI-18 / UI-29: a failed **Add to this contact** writes the raw error onto that button. (inferred from the code: directory/frontend/record.js:1084-1087)
- UI-18: closed by the × and by a click outside. (inferred from the code: directory/frontend/record.js:1803-1804)

### Compose pop-up (Compose, Reply, Reply all, Forward on a Contact)

- UI-18: the foot reads **Cancel** then **Send**: Cancel is on the left. (inferred from the code: directory/frontend/record.js:1427-1431)
- UI-18: "Discard this draft?" opens a second pop-up stacked on the composer. The rule wants the question in the composer's foot. (inferred from the code: directory/frontend/record.js:742-761, record.html:153-164)
- UI-18: in that question, **Keep writing** is on the left and **Discard draft** is a gold main button on the right; a click outside closes it. The rule wants the way back rightmost and grey, and a danger action never gold (choices 9 and 10). (inferred from the code: directory/frontend/record.html:159-162, record.js:1810)
- UI-18 / UI-10: choosing a template over typed text shows "Replace current content? [Replace] [Keep my draft]" inside the form, under the template box. The rule wants the question in the foot. (inferred from the code: directory/frontend/record.js:1292-1301)
- UI-9: **Cc**, **Bcc** and **Start fresh** are buttons styled as links. (inferred from the code: directory/frontend/record.js:1166-1167, 1516, record.css:101)
- UI-14: Ctrl+Enter does not send, and the window is fixed in size, not resizable. The rule's composer has both. (inferred from the code: directory/frontend/record.js:1109-1769, record.css:60)
- UI-16 / UI-27: "Some placeholders couldn't be filled: a, b, c — review the draft before sending." joins the names with commas and has a dash aside. (inferred from the code: directory/frontend/record.js:1324-1325)
- UI-27: the From line can read "no CBM email on your profile — sending won't work", lower-case and with a dash aside. (inferred from the code: directory/frontend/record.js:1124, 1128)
- Pass in doubt, UI-14 / UI-12: closing with typed text asks first, the draft is kept in the browser, a failed CRM write-back offers **Retry recording**, and the message box is `CBMRichText`.

### New code pop-up (Other actions ▾ → New code, on a Contact)

- UI-18: after success the only button is **Close**, drawn gold as a main action. The rule wants Close in neutral grey. (inferred from the code: directory/frontend/record.js:444-445)
- UI-27: the success reads "Code made." or "Code replaced.", a telegraphic fragment. (inferred from the code: directory/frontend/record.js:443)
- UI-27: the server's refusals say "Only Marketing Management team members mint a new code." and "This deployment has no CRM credential for the code write.": jargon and internal words. (inferred from the code: directory/router.py:146, 157)
- Pass in doubt, UI-18: it is a native `<dialog>` with no ×, Cancel rightmost, and the error shown inside it.

### Company record (`/directory/companies/record/{id}`, the pilot)

- UI-13: the Edit pop-up's address has no paste-parser on this page. `record.html` never loads `address-paste.js` or `address-paste.css`, so `CBMAddress` is missing and the five boxes stay plain (choice 33 promises the parser). (inferred from the code: directory/frontend/record.html:166-180, frontend/shared/editform.js:161-166)
- UI-11: `record.html` does not load `datetime.js`, so any date-and-time field the Edit pop-up offers falls back to the browser's date box and loses its time. None of today's Company fields is one, as far as the code shows. (inferred from the code: directory/frontend/record.html:166-180, frontend/shared/editform.js:78-84)
- UI-16: the People summary reads "5 contacts: Ann Lee, Bo Chan, Cy Diaz and 2 more", three names joined by commas. (inferred from the code: frontend/shared/viewscreen.js:173-175)
- UI-16: a header fact holding several values, such as Company type, is joined with commas. (inferred from the code: frontend/shared/viewscreen.js:111)
- UI-36: tabs show no counts and there is no **More ▾**; choice 34 holds both until phase 6. The tab bar does not stay visible while a tab scrolls. (inferred from the code: directory/frontend/record.css:9)
- Pass in doubt, UI-9 / UI-25: the View screen's header has **Edit** but no **Other Actions ▾**; the page's own menu is hidden because a Company has no lesser action today.
- ~~Pass in doubt, UI-25 / UI-28: the designed View screen, the Edit pop-up with drafts, the Unsaved changes line and the Details tab in the address are as choices 27 to 34 describe.~~ Struck: not a pass; see the two new lines below on the address and the Discard question.
- UI-4 and UI-24: The View screen's panels sit in one narrow column about a sixth of the window wide (about 330 of 1,950 pixels), and the rest of the page is empty. The rule wants the fields packed across the full width, several to a row. (seen on screen)
- UI-36: Choosing a tab rewrites the address to the grid's, `/directory/companies/#analytics`, dropping the record. Reloading then lands on the Companies grid, not on the record. The rule wants the record and its open tab in the address. (seen on screen)
- UI-18 and UI-28: Opening Edit and pressing Escape with nothing typed asks "Discard your changes?" in the foot. The rule wants Close to close at once when nothing would be lost. (seen on screen)
- UI-28: In the Edit pop-up the phone shows unformatted, "+12165550188", and Industry sector is cut short in its box ("Accommodation and Food Ser"). The rule wants phone numbers tidied and fields sized to what they hold. (seen on screen)
- UI-24: The Edit pop-up's labels repeat their group: "Address: Street", "Address: City", "Address: ZIP code". The rule wants Street, City, ZIP code under the group's own label. (seen on screen)
- ~~UI-8: **Other actions ▾**, the Communications tab and the Events tab are on the page but hidden. (seen on screen, read from the page)~~ Struck: ruled by question 2 (Doug, 12-10-26, option A): an action whose feature is switched off, or whose CRM field does not exist, is left out by design.
- UI-6: The status chip "Prospect" is plain grey text without a tint. Choice 29 wants anything that is not a known status shown in navy. (seen on screen)

### Contacts tab on the Company record

- UI-5: the list and its preview pane have no divider; the rule puts `splitpane.js` between a grid and its preview. (inferred from the code: directory/frontend/record.html:89-102, record.css:143-149)
- UI-25 / UI-24: the preview draws the contact's CRM layout, labels beside values. (seen on screen; code: directory/frontend/record.js:571-585)
- UI-29: a failed preview shows the raw error text. (inferred from the code: directory/frontend/record.js:565-568)

### Mentor profile page (`/directory/mentors/record/{id}`)

- UI-30: the page draws its own "← Mentor directory" link at the top left. The shared header folds the rest of the page's header but keeps this link, so the page shows two ways back. (seen on screen; code: directory/frontend/mentor.html:17-19, frontend/shared/header.js:519-537)
- UI-25: the page is designed for reading, but its arrangement is not declared in `directory/views.py` nor written in `directory/CLAUDE.md`, and no field is marked Always shown or Shown when filled: an empty section simply disappears. Its header has no **Edit** (even on the member's own page) and no **Other Actions ▾**. Listed once for the Mentor record type. (inferred from the code: directory/frontend/mentor.js:131-219, mentor.html:33-92)
- ~~UI-6: a navy gradient hero with a shadow, cards with shadows, gold underlined serif card titles, a cream "Get to know them" card and a blue availability card. The rule wants white panels without shadow, the navy head band, and colour only for status. (seen on screen; code: directory/frontend/mentor.css:17-27, 106-125, 174)~~ Struck: ruled by question 18 (Doug, 12-10-26, option B): the mentor page keeps its own warm look, a recorded exception to UI-6.
- UI-24: in **Reach out** the label sits on the left and the value on the right of the same line. The rule wants the label above a strong value. (seen on screen; code: directory/frontend/mentor.css:210-221)
- UI-32: the birthday is hand-formatted from a month list ("December 9"). (inferred from the code: directory/frontend/mentor.js:100-107)
- UI-27: the availability reads "2 of 5 openings open". (inferred from the code: directory/frontend/mentor.js:250)
- UI-34: the side divider has no spoken name or value, and removes its focus outline in favour of a colour change. (inferred from the code: directory/frontend/mentor.html:71-72, mentor.css:99-100)
- Pass in doubt, UI-4: the About, Background and Personal interests text is held to 78 characters a line (`max-width: 78ch`) inside a full-width card. It is a reading measure on a block of text, not a page, form or panel cap; see Questions. Confirmed a pass by question 4 (Doug, 12-10-26).
- Pass in doubt, UI-14: email addresses are compose links; the `mailto:` in the code is a fallback used only if the composer script failed to load.
- UI-30: The page offers three ways back: **← Back to Mentors** at the top left, the page's own "← Mentor directory", and "« Workspace" at the right. The header names the application only as "Mentor". (seen on screen)
- UI-27: "0 years mentoring (since 2026)" shows a zero count for a member who began this year. (seen on screen)

## My Email (`/myemail/`)

### My Email inbox

- UI-31: the filters are a row of three toggle buttons (All, Unread, Awaiting your reply), not a drop-down list, and no chip or **Clear filters** shows. (inferred from the code: myemail/frontend/index.html:35-39)
- UI-31: the search box has no Clear button. (inferred from the code: myemail/frontend/index.html:40)
- UI-34: the search box has no label or `aria-label`; its only name is the placeholder. (inferred from the code: myemail/frontend/index.html:40)
- UI-34: the first column's heading is empty, so a screen reader gives it no name. (inferred from the code: myemail/frontend/index.html:51)
- UI-6 / UI-34: an unread conversation is marked by a blue dot whose only words are a tooltip; bold text is the only other sign. (inferred from the code: myemail/frontend/app.js:226-229)
- UI-18 / UI-27: **Mark all as read** with nothing unread writes "Nothing unread — you're all caught up." onto the page. It is a message on the page, it cheers, and it carries a dash aside. (inferred from the code: myemail/frontend/app.js:114)
- UI-18: after **Mark all as read**, "Marked 12 conversations as read." is written onto the page. The rule shows a success with nothing to decide on the pressed button. Choice 7 holds status lines until conversion. (inferred from the code: myemail/frontend/app.js:119)
- UI-18 / UI-29: a failed **Mark all as read** or a failed load writes the raw error onto the page in a red line (`me__notice is-error`). The bridge does not catch it, because the class matches none of its patterns. (inferred from the code: myemail/frontend/app.js:45-50, 122, 163)
- UI-29: with the email integration off, or the server down (503), the page shows only the error line and a link to the sign-in page; with the bridge on, the line moves into a pop-up and the page is left blank. (seen on screen; code: myemail/frontend/app.js:41-43, 84-87, 162; index.html:28-31)
- UI-29: a search or filter that finds nothing reads "No conversations match this view." The rule wants what was searched, with **Clear search** and **Clear filters**. (inferred from the code: myemail/frontend/app.js:212-214)
- UI-29: the server's own exception text reaches the member after a colon when the CRM fails. (inferred from the code: myemail/router.py:85)
- UI-29: the refusal reads "Your account is not authorized to use My Email (requires one of the management-tool teams)." The rule wants the teams named and who can grant them. (inferred from the code: myemail/router.py:47-53)
- UI-32: dates are hand-formatted with `toLocaleDateString` and `toLocaleTimeString`; today's messages show a bare time with no "Today", and other dates show "Wed, Dec 9 2:30 PM" with no year. (inferred from the code: myemail/frontend/app.js:67-77)
- UI-9: **Mark all as read** and **Refresh** follow the search box wherever it ends, rather than sitting on the right. (inferred from the code: myemail/frontend/styles.css:12, 19)
- UI-27: the delivery-failed chip reads "✕ delivery failed" in lower case, and its tooltip "the last email did NOT reach the recipient" shouts in capitals with a dash aside. (inferred from the code: myemail/frontend/app.js:232-233)
- UI-34: the chips (0.74rem), the column headings (0.78rem), the counts (0.78rem) and the record tags (0.8rem) are below 13 pixels. (inferred from the code: myemail/frontend/styles.css:17, 26, 34, 37)
- UI-33: when the sign-in has ended, the page sends the member to the sign-in page. (inferred from the code: myemail/frontend/app.js:40, 92, 121, 161)
- UI-6: the page uses no panels with the navy head band. (inferred from the code: myemail/frontend/index.html:33-61)
- Pass in doubt, UI-7: the purpose line under the title ("Every conversation on the records you manage…") is in the page's own header, which the shared header folds away (`__sub`). It still sits in the HTML and would show with the header switch off. (inferred from the code: myemail/frontend/index.html:20, frontend/shared/header.js:522)
- UI-18 and UI-27: With the email integration off, the page shows a "Message" pop-up reading "The email integration isn't enabled on this deployment.", and after Close only "Return to the sign-in page" is left. The member is signed in, so the link points the wrong way. (seen on screen)

### Conversation pop-up (a row in My Email)

- UI-18: closed by an × and by a click on the dimmed page behind. (inferred from the code: myemail/frontend/index.html:77, app.js:125-126)
- UI-20: each linked record gets its own gold **Open … — reply there** button, so a conversation on two records shows two gold main buttons. (inferred from the code: myemail/frontend/app.js:316-329)
- UI-27: "Open Riverside Bakery — reply there" carries a dash aside. (inferred from the code: myemail/frontend/app.js:327)
- UI-34: a hand-built pop-up: the keyboard is not moved into it, not held there, and not returned to the row. (inferred from the code: myemail/frontend/app.js:278-283, 337)
- Pass in doubt, UI-18: **Close** is rightmost, the middle scrolls while the head and foot stay, and the pop-up is about 94% by 88% of the window. Errors inside it stay inside it.

## Submission Admin (`/ops/`)

### The submissions queue (`/ops/`)

- UI-18: A failed load, a failed Re-drive, Approve, Discard, Company or Profile decision, and a failed Sync receipts all write red text into a line above the grid. The member may not notice it. The rule wants a message pop-up. The line is `role="status"` with class `is-error`, which the bridge does not catch. (inferred from the code: ops/frontend/app.js:126, ops/frontend/index.html:58)
- UI-18: A successful Re-drive, Discard, company or profile decision writes a green sentence above the grid ("Re-queued 1a2b3c4d — the worker will pick it up."). The rule wants a plain success shown on the pressed button, as "Re-queued ✓". Choice 7 defers status lines, so this is owed at conversion. (inferred from the code: ops/frontend/app.js:557, ops/frontend/app.js:569)
- UI-18: Sync receipts reports its result as a sentence on the page, with "FAILED (see the error log)" in capitals when some failed. A failure should be a pop-up that says what happened and what to do. A clean run should show on the button. (inferred from the code: ops/frontend/app.js:194-207)
- UI-10: Re-drive and Approve confirm by changing the button's own words to "Re-drive?" or "Create CRM records?" and waiting for a second click. The rule wants a confirmation pop-up that says what the action will do. (inferred from the code: ops/frontend/app.js:176-187, ops/frontend/app.js:529-552)
- UI-10: Discard ▾, Company ▾ and Profile ▾ in a grid row open a small drop-down form with a text box and reason buttons. The rule wants every action to open a pop-up, never a form drawn in a drop-down. (inferred from the code: ops/frontend/app.js:580-696)
- UI-18: Those drop-down forms close on any click outside them, so a typed note is lost. A pop-up closes only by its buttons. (inferred from the code: ops/frontend/app.js:613, ops/frontend/app.js:656, ops/frontend/app.js:693)
- UI-9: The Profile ▾ list carries a sentence of explanation under its one item ("The same person? Use Discard, and copy anything new…"). Items in a drop-down list carry no description; the pop-up says what the action does. (inferred from the code: ops/frontend/app.js:687-691)
- UI-8: Discard with the reason Other and an empty note only changes the box's hint text and puts the cursor in it. The rule wants a pop-up naming the missing input. (inferred from the code: ops/frontend/app.js:599-603)
- UI-8: The "different company" choice with no name does the same: it only changes the hint text. (inferred from the code: ops/frontend/app.js:648)
- UI-20: Company ▾ and Profile ▾ in a grid row are gold main-action buttons. Buttons among the content are compact, pale navy, never gold. (inferred from the code: ops/frontend/app.js:627, ops/frontend/app.js:668)
- UI-34: Row buttons use 12-pixel text, and the count chips, status badges and several labels use 10 to 12 pixels. No text may be smaller than 13 pixels at Standard size. (inferred from the code: ops/frontend/styles.css:40, ops/frontend/styles.css:70, ops/frontend/styles.css:82)
- UI-27: The metrics line reads "backlog: 3 · needs attention: 0 · oldest pending: 5 min · avg delivery: 4s". These are lower-case fragments and internal words; the application's own rule is that "pending" never renders. On failure it reads "metrics unavailable". The rule wants plain sentences in the member's words. (seen on screen; code: ops/frontend/app.js:253, ops/frontend/app.js:262-271)
- UI-27: The count chips read "total: 12", "open: 4", "resolved: 8" in lower case. (seen on screen; code: ops/frontend/app.js:306-315)
- UI-27: The Sync receipts tooltip says "the hourly sweep, on demand", and the success messages name "the worker". These are internal words. (inferred from the code: ops/frontend/index.html:53, ops/frontend/app.js:557)
- UI-14: The Submitter column shows the email address as plain text. Every email address on a staff page should open the composer. (inferred from the code: ops/frontend/app.js:344, ops/frontend/app.js:495-497)
- UI-32: Received dates are formatted by hand with `toLocaleString` and no year ("Dec 9, 2:30 PM"). The rule wants the shared formatting, `Dec 9, 2026`. (inferred from the code: ops/frontend/app.js:153-156)
- UI-32: The Last activity column shows "40 days ago" at any age. "2 days ago" is allowed only under a week; older activity shows the date. (inferred from the code: ops/frontend/app.js:158-166, ops/frontend/app.js:390)
- UI-29: An empty queue says only "No submissions match." It does not say the queue opens on open submissions only, and offers no **Clear search** or **Clear filters**. (seen on screen; code: ops/frontend/index.html:65, ops/frontend/app.js:459)
- UI-31: The search box is the page's own, not the grid's: no highlighting of the matched text, no chips for active filters, and the count chips stand in for "12 of 184". Choice 19 defers this to conversion. (inferred from the code: ops/frontend/index.html:24-27, ops/frontend/app.js:217)
- UI-31: The filters are not remembered between visits; the response filter is reset to "Open" each time. (inferred from the code: ops/frontend/app.js:82)
- UI-29: When the whole page fails to load it shows "The server isn't responding right now. Please try again in a moment." with only a link back to the sign-in page. The rule wants **Try again**, **Home** and a reference to copy. (inferred from the code: ops/frontend/app.js:121-125, ops/frontend/index.html:37-40)
- UI-29: A member without the team sees "Your account is not authorized to use Submission Admin (requires the Marketing Admin Team team)." The word "team" is doubled, and the line does not say who can grant it. The page still offers "Return to the sign-in page", which does not help. (inferred from the code: ops/router.py:55-61, ops/frontend/index.html:39)
- UI-29: Server errors pass raw text through: a CRM failure becomes "message: <the exception's text>", and "Durable store is not configured." reaches the member. (inferred from the code: ops/router.py:69, ops/router.py:108, ops/router.py:898)
- UI-4: The message panel shown when the page cannot open is capped at 420 pixels wide. (inferred from the code: ops/frontend/styles.css:24)
- ~~UI-8: Other correspondence is hidden unless the shared mailbox is set up on this deployment. In doubt: this is a deployment setting, not a permission, so it may count as "left out by design". (seen on screen; code: ops/frontend/index.html:51, ops/frontend/app.js:1546)~~ Struck: ruled by question 2 (Doug, 12-10-26, option A): an action whose feature is switched off, or whose CRM field does not exist, is left out by design.
- Pass in doubt, UI-9: the Reference cell is a button drawn as blue link text. It opens the submission's own view, which is navigation, so it was left as a pass. (inferred from the code: ops/frontend/app.js:476-481, ops/frontend/styles.css:67-69)
- UI-20: The count chips "total: 0" and "open: 0" are buttons drawn as chips. The rule says a button is never confused with a chip. (seen on screen)
- UI-19: The training reminder sits under the search box and the Email templates button, not directly under the header. (seen on screen)
- Not checked: a submission and its pop-ups, Approve and reply?, Other correspondence and the correspondence thread, because the queue on the Association's training system is empty and Other correspondence is switched off.

### Email templates (`/shared/template-editor.html`, from Submission Admin's **Email templates**)

No code-half reader covered this page (`frontend/shared/template-editor.html`); every line here was found on screen, as Mark Marketing.

- UI-22: The template list pages with **Previous** and **Next**. The rule wants one list that scrolls. (seen on screen)
- UI-27: Templates the application finds by name show the CRM's internal names, such as "EventCancelled" and "EventReminder", each with a "Found by name" chip. The rule wants the member's words, such as "Event cancelled". (seen on screen)
- UI-25 and UI-28: Opening a template goes straight to an edit page, not a View screen with **Edit** opening a pop-up. (seen on screen)
- UI-30: The edit page has two ways back: **← Back to Submission Admin** in the header and a small **Back to the list** above the title. (seen on screen)
- UI-9: The menu reads "Other actions ▾" with a small a; the rule names it **Other Actions ▾**. (seen on screen)
- UI-27: The help under the fields reads "Two pairs of square brackets are filled by the event emails… Never use two pairs of curly brackets, the CRM erases them.", which explains the system rather than what to do. (seen on screen)
- UI-24: The Name field is shown as a greyed input box with a note under it, rather than as a read-only label and value. (seen on screen)
- Not checked: Save, Preview, New template and Other actions, because each may change a template.

### A submission (`/ops/?submission=<id>`): Overview, Details, Communications

- UI-25: A submission has no designed View screen. The Overview is a rail of every payload field in alphabetical order with machine-made labels, and the Details tab is raw JSON. (inferred from the code: ops/frontend/app.js:933-968, ops/frontend/app.js:1126-1165)
- UI-36: The record opens on Overview, and its tab named Details holds raw payload JSON. The rule wants Details first, as the View screen, and the record to open on it. (inferred from the code: ops/frontend/app.js:723-727, ops/frontend/app.js:763)
- UI-36: The open tab is not part of the page's address, so a reload or Back loses it. The Communications tab shows no count. (inferred from the code: ops/frontend/app.js:729-737)
- UI-30: The page's own button reads only "← Back". It should name where it returns: "← Back to Submissions". The detail is drawn in place without changing the address, so the browser's own Back does not return to the queue, and the queue reloads from the top. (inferred from the code: ops/frontend/index.html:114, ops/frontend/app.js:218)
- UI-24: The facts rail puts each label to the left of its value in the same size, and shows an empty value as "—". The rule wants a small grey label above a strong value, and "Not set". (inferred from the code: ops/frontend/app.js:923-931, ops/frontend/styles.css:126-129)
- UI-27: Payload keys are shown as labels made from their code names ("Sms consent", "Campaign link", "Lead code", "Referring partner id"). The Details tab shows headings such as "Delivery overrides (staff decision)", "Progress (created so far)" and "Result" over JSON. These are internal words. (inferred from the code: ops/frontend/app.js:902-905, ops/frontend/app.js:1143-1147)
- UI-16: A list answer in the payload is joined with commas on one line. (inferred from the code: ops/frontend/app.js:911)
- UI-10: Close ▾ opens a drop-down form with a note box and reason buttons, and it closes on any click outside. The rule wants a pop-up. (inferred from the code: ops/frontend/app.js:820-841)
- UI-10: Re-drive and Approve in the header use the same two-click button confirmation as the grid. (inferred from the code: ops/frontend/app.js:813)
- UI-18: Every result of Close, Reopen, Comment and the header actions is written into a line under the header (`detailNotice`, `role="status"`, class `is-error`). The bridge does not catch it. A close whose CRM write failed shows its warning there in red. (inferred from the code: ops/frontend/app.js:852-880, ops/frontend/index.html:121)
- UI-8: Comment with an empty box only puts the cursor in the box. The rule wants a pop-up naming the missing input. (inferred from the code: ops/frontend/app.js:1034)
- UI-34: The comment box and the Close and Discard note boxes have no label, only a hint inside the box. (inferred from the code: ops/frontend/app.js:1028, ops/frontend/app.js:588-590, ops/frontend/app.js:826-827)
- UI-14: Where the shared composer is not available, "Email the submitter" becomes a bare `mailto:` link. (inferred from the code: ops/frontend/app.js:1268-1270)
- UI-20: "Email the submitter", "Refresh" and "Show all N messages" are white buttons with a thin border on a white panel, in 12-pixel text. A button's fill must stand out from its background, and compact text is 13 pixels. (inferred from the code: ops/frontend/styles.css:139-141)
- UI-27: The activity feed uses an emoji (💬) for a comment, and the bounce card says "Your reply could NOT be delivered — the address rejected it." with capitals and a dash aside. The Discussion empty line is "No comments yet — start the thread for other admins." with a dash aside. The column hints read "internal · staff only" and "automatic" as fragments. (inferred from the code: ops/frontend/app.js:1057-1061, ops/frontend/app.js:1328, ops/frontend/app.js:1003, ops/frontend/app.js:1010, ops/frontend/app.js:1069)
- UI-32: Message dates, comment tooltips and fact dates use `toLocaleString` with no year. (inferred from the code: ops/frontend/app.js:940, ops/frontend/app.js:1320)
- UI-29: When the conversation cannot be read, the server's raw reason is shown as the message. (inferred from the code: ops/frontend/app.js:1289, ops/router.py:588, ops/router.py:619)
- UI-34: The tab buttons carry `role="tab"` but there are no tab panels linked to them and no arrow-key movement. The drop-down menus (Close ▾, Discard ▾) do not open with Enter, move with arrows or close with Escape. (inferred from the code: ops/frontend/app.js:752-758, ops/frontend/app.js:820-841)

### Pop-up: Approve and reply? (from "Email the submitter" on a held email)

- UI-18: Cancel sits to the left of the action button. The rule wants Cancel rightmost. (inferred from the code: ops/frontend/app.js:1233-1243)
- UI-18: A click outside the pop-up closes it. (inferred from the code: ops/frontend/app.js:1241)
- UI-18: It is a hand-built pop-up, not the shared one; choice 8 keeps its look until conversion. Its action button reads "Approve & write reply", which is fine, but its text uses bold words mid-sentence and a dash aside (UI-27). (inferred from the code: ops/frontend/app.js:1198-1245)

### Other correspondence (`/ops/`, from the Other correspondence button)

- UI-7: A purpose paragraph sits under the title ("Inbound email on the shared info@ mailbox that isn't tied to a submission — usually a reply…"). The rule forbids a purpose line under a title. (inferred from the code: ops/frontend/index.html:82-84)
- ~~UI-4: That paragraph is capped at 70 characters wide, and the snippet in each row at 60. (inferred from the code: ops/frontend/styles.css:307, ops/frontend/styles.css:310)~~ Struck: ruled by question 4 (Doug, 12-10-26, option A): a block of running text may be held to about 75 characters a line; never a field, grid or panel.
- UI-6 and UI-18: When the mailbox cannot be read, the reason is shown in the green success colour, because a warning is drawn with the success class. A warning must be amber and in a pop-up. (inferred from the code: ops/frontend/app.js:1421, ops/frontend/app.js:126-130)
- UI-18: A failed load writes red text on the page (`corrNotice`, not caught by the bridge). (inferred from the code: ops/frontend/app.js:1425, ops/frontend/index.html:85)
- UI-30: "← Back" does not name where it returns. (inferred from the code: ops/frontend/index.html:74)
- UI-32: Last message dates use `toLocaleString` with no year. (inferred from the code: ops/frontend/app.js:1455)
- UI-31: This grid has no search and no count. (inferred from the code: ops/frontend/index.html:86-93)

### Pop-up: a correspondence thread (from a row of Other correspondence)

- UI-18: It closes with an × in its corner, has no Close button at the foot, and closes on a click outside. (inferred from the code: ops/frontend/index.html:104, ops/frontend/app.js:222-223)
- UI-18: Its one action, "↩ Reply", sits in the header, not at the foot. Reply opens the composer over this pop-up, so two pop-ups stack. (inferred from the code: ops/frontend/app.js:1497-1515)
- UI-18: It is about 60rem wide at most, not about 90% of the window. (inferred from the code: ops/frontend/styles.css:316)
- UI-29: A failed load shows the raw error text in the pop-up, with no **Try again**. (inferred from the code: ops/frontend/app.js:1483-1486)

## The activity page (`/activity/`)

### Activity (`/activity/`)

- UI-11: From and To are the browser's raw date boxes. The rule wants the shared date control. (inferred from the code: activity/frontend/index.html:38-39)
- UI-18: "Choose a person, or both a From and a To date.", "The From date is after the To date." and "There is nothing to export…" are written in a red line on the page (`ac__notice`, `role="status"`). The bridge does not catch it. The rule wants a pop-up. (inferred from the code: activity/frontend/app.js:31, activity/frontend/app.js:44, activity/frontend/app.js:57-58, activity/frontend/index.html:43)
- UI-27: "There is nothing to export — no change matches the filters." uses a dash aside. (inferred from the code: activity/frontend/app.js:44)
- UI-29: Before the member asks, the area below the form is blank. The rule wants it to say what will be there. (inferred from the code: activity/frontend/app.js:71-80, frontend/shared/history.js:173-175)
- UI-29: A member without the team sees the server's 403 text with a link back to the sign-in page, which does not help. (inferred from the code: activity/frontend/app.js:87-90, activity/frontend/index.html:28-31)
- UI-29: A bad date sent to the server returns the raw exception text. (inferred from the code: activity/router.py:88)
- UI-5: The page has two sets of From and To boxes: its own question form above, and the shared History panel's filters below. The member sees four date boxes and two "Person" lists. The rule's toolbar is one row of filters, then Search. (inferred from the code: activity/frontend/index.html:34-42, frontend/shared/history.js:153-156)
- Pass in doubt, UI-10: the question form above the list is a filter bar, not an action form, so it was not listed as "a form drawn above a grid".
- Pass in doubt, UI-4: `.ac` sets `max-width: none`, so the page is not capped.

## Analytics (`/analytics/`)

### The dashboards (`/analytics/`)

- UI-11: The custom range's From and To are the browser's raw date boxes. (inferred from the code: analytics/frontend/index.html:44, analytics/frontend/index.html:46)
- UI-18: A failed page load, the comparison's reason, and "Choose both a From day and a To day, then click Apply." are written in an amber line above the panels (`an__notice`, `role="status"`). The bridge does not catch it. (inferred from the code: analytics/frontend/app.js:93-98, analytics/frontend/app.js:215-216, analytics/frontend/app.js:260-261, analytics/frontend/index.html:66)
- UI-8: Manage is hidden from a member who is not an author. The rule wants it shown, with a pop-up saying why it cannot open. (inferred from the code: analytics/frontend/index.html:58, analytics/frontend/app.js:1360)
- UI-29: A panel that fails to draw says "Could not render this panel." with no **Try again**. (inferred from the code: analytics/frontend/app.js:230)
- UI-32: A panel's "as of" time is formatted by hand with `toLocaleString` and no year. (inferred from the code: analytics/frontend/app.js:110-114, analytics/frontend/app.js:222)
- UI-27: A panel's freshness reads "live" or "as of Dec 9, 2:30 PM" as a lower-case fragment. (inferred from the code: analytics/frontend/app.js:222)
- UI-29: A page with no panels says "No panels on this page yet." with no way forward for an author. With no pages at all it says "No pages yet — use Manage to create one.", with a dash aside. (inferred from the code: analytics/frontend/app.js:247, analytics/frontend/app.js:1405)
- UI-4: The message panel shown when the page cannot open is capped at 34rem. (inferred from the code: analytics/frontend/styles.css:32-33)
- UI-34: The page tabs carry `role="tab"` with no linked panels and no arrow keys. (inferred from the code: analytics/frontend/app.js:124-127)
- UI-34: Several labels are 11 to 12 pixels (the Manage filter labels, table headings, tags, panel heads). (inferred from the code: analytics/frontend/styles.css:72, analytics/frontend/styles.css:88, analytics/frontend/styles.css:92, analytics/frontend/styles.css:149)
- Seen as Mentor Admin, who gets one page, the feedback dashboard, with no page choice and no Manage. Its panel heads are plain text on white (Shared pieces 44), each carries a tiny "live" tag, and empty panels say "Nothing to show." (Shared pieces 45). (seen on screen)
- Seen as Admin, with four pages (Campaigns, System Analytics, Feedback, Ambassador Program) and Manage. UI-28 and UI-35: "Touches by campaign" squeezes thirteen columns into the panel, so kinds and statuses break inside the word ("Postc / ard", "Complet / e"). UI-22: counts read "7 rows" and "5 rows". (seen on screen)
- UI-30: The Manage view adds **← Back to dashboards** under the header's own **← Back to Chapter News**, the last application visited (Shared pieces 17a). (seen on screen)
- UI-9: Each Manage row's menu reads "Other actions ▾" with a small a. (seen on screen)

### The Analytics agent pane (from "Ask the Analytics agent")

- UI-18: Every message of the pane ("Describe the chart you want first.", "Sent. The analytics authors will see it…", a failed send) is a line in the pane (`agentNotice`, `role="status"`). The pane is not a pop-up, and the bridge does not catch it. (inferred from the code: analytics/frontend/agent.js:17, analytics/frontend/agent.js:149, analytics/frontend/index.html:137)
- UI-18: Success after Save to library, Add to a page and Ask an author writes a sentence in the pane, where the rule wants it on the pressed button. (inferred from the code: analytics/frontend/agent.js:124, analytics/frontend/agent.js:132, analytics/frontend/agent.js:144)
- UI-27: The pane says "Charts here are computed with …" and each preview "computed with …", as fragments. (inferred from the code: analytics/frontend/agent.js:32, analytics/frontend/agent.js:69)
- Pass in doubt, UI-18: the pane sits beside the page rather than over it, which UI-18 allows for something used alongside the page.

### Pop-ups from the agent pane: Delete this conversation, Ask an author to add this, Save to library, Add to a page

- Pass in doubt, UI-18: these use a `<dialog>` with the action left and Cancel rightmost, and show a failure inside the pop-up.
- UI-18: "The conversation" (from a suggestion's Other actions) has two buttons: a gold "Close" that runs nothing and a grey "Cancel". It should have one grey Close. (inferred from the code: analytics/frontend/agent.js:182-184)

### Manage: Metric library (`/analytics/`, Manage, Metrics)

- UI-20: Each row's Edit is a gold main-action button. Buttons among the content are compact, pale navy, never gold. (seen on screen; code: analytics/frontend/app.js:468)
- UI-16: The Used by column joins page names with commas. (inferred from the code: analytics/frontend/app.js:320)
- UI-27: The Key column shows each metric's internal key in a code font, and the search hint says "Search name, key or record type…". (seen on screen; code: analytics/frontend/app.js:304, analytics/frontend/app.js:317, analytics/frontend/index.html:91)
- UI-18: "The baseline of … is saved." and "The share and its two counts are saved in the library." appear in a line on the Manage view after the pop-up closes. A plain success belongs on the pressed button. (inferred from the code: analytics/frontend/app.js:561, analytics/frontend/app.js:701)
- UI-18: A failed list load is shown as plain text in place of the list, and other Manage messages go to `manageNotice` (`role="status"`), which the bridge does not catch. (inferred from the code: analytics/frontend/app.js:294, analytics/frontend/index.html:83)
- UI-29: A failed list load shows the raw error with no **Try again**. (inferred from the code: analytics/frontend/app.js:294)
- UI-31: Search and filters are the page's own, not the grid's, and are not remembered between visits. Choice 19 defers this. (inferred from the code: analytics/frontend/app.js:369-454)
- UI-8: The Suggestions tab is hidden from members who are not authors. In doubt: the whole Manage view is for authors, so a non-author never reaches it. (inferred from the code: analytics/frontend/agent.js:204)
- Pass in doubt, UI-9 and UI-10: row actions are one button plus **Other actions ▾**, on the right, and every action opens a pop-up. The guard test covers this view.

### Manage: Pages (`/analytics/`, Manage, Pages)

- UI-20: Each row's Edit is gold, as in the metric library. (inferred from the code: analytics/frontend/app.js:1025, analytics/frontend/app.js:1033)
- UI-27: The Key column again shows internal keys. The hint under the list reads "Tip: Edit a built-in page (e.g. System Analytics) to add, remove, or reorder its panels — including your own metrics.", with "Tip:", "e.g." and a dash aside. (inferred from the code: analytics/frontend/app.js:1009, analytics/frontend/app.js:1042)
- UI-29: A failed list load shows the raw error with no **Try again**. (inferred from the code: analytics/frontend/app.js:1003)

### Manage: Suggestions (`/analytics/`, Manage, Suggestions)

- UI-32: The Sent column shows a raw `2026-12-09` cut from the stamp. (inferred from the code: analytics/frontend/agent.js:179)
- UI-20: Each row's "Open in the metric builder" is a gold button. (inferred from the code: analytics/frontend/agent.js:181)
- UI-29: A failed load shows the raw error. (inferred from the code: analytics/frontend/agent.js:168)

### The editor pop-up (New metric, Edit metric, New page, Edit page, Baseline, Share of these records, every confirmation)

All of these share one hand-built pop-up (`editorModal`); choice 8 keeps its look until conversion. How it fails UI-18:

- UI-18: It closes with an × in its corner and on a click on the dimmed page behind. (inferred from the code: analytics/frontend/index.html:150, analytics/frontend/app.js:1372-1373)
- UI-18: Escape does not close it, and Enter does not run the main action. Escape only closes the Other actions menus. (inferred from the code: analytics/frontend/app.js:465)
- UI-18: It is at most 720 pixels wide, not about 90% of the window, though the metric and page editors are long forms. (inferred from the code: analytics/frontend/styles.css:120)
- UI-18: A pop-up that only explains, such as "Edit 'X'" for a built-in that reads the application's data, or the Baseline pop-up for a list, offers only "Cancel". Where nothing would be lost the button reads Close. (inferred from the code: analytics/frontend/app.js:502, analytics/frontend/app.js:577-579, analytics/frontend/app.js:1329)
- UI-18: Opening "Share of these records…" from inside the metric editor replaces the metric editor's content in the same pop-up. Cancel then throws away the metric being built. (inferred from the code: analytics/frontend/app.js:648-705)
- UI-34: Focus does not move into the pop-up when it opens and is not kept inside it. (inferred from the code: analytics/frontend/app.js:1324-1331)
- UI-28: The editors mark no field as Required, check only on Save, keep no draft, and save every field rather than the changed ones. (inferred from the code: analytics/frontend/app.js:935-943, analytics/frontend/app.js:1211-1219)
- UI-27: The metric editor shows field types in brackets ("Status (enum)"), operators as symbols and "in (comma list)", and the hint "e.g. mentorProfileId" for the record link field. The page editor asks for teams as free text, "Teams (comma) — blank = default view team". These are internal words and codes. (inferred from the code: analytics/frontend/app.js:679, analytics/frontend/app.js:800, analytics/frontend/app.js:39-42, analytics/frontend/app.js:717, analytics/frontend/app.js:1161, analytics/frontend/app.js:1178)
- UI-7: The page editor still asks for a "Subtitle", which is a purpose line under a page title. The shared header now folds it away, so the member types a subtitle that is never shown. (inferred from the code: analytics/frontend/app.js:1127, analytics/frontend/app.js:1222, analytics/frontend/app.js:245)
- UI-29: The preview shows the server's raw error text. (inferred from the code: analytics/frontend/app.js:925)

## Event Administration (`/events/`)
- Not checked on screen: `/events/` answers the raw JSON `{"detail":"Not found"}` on the local copy, because Event Administration is switched off there. UI-29: a member who follows an old link sees that raw text, not a page. (seen on screen)

### The events list (`/events/`)

- UI-3 · The warning shown when the public website is not yet reading from the application names the Cleveland chapter's website, "clevelandbusinessmentors.org", on every chapter's page. It sits at the top of the list after the page opens. The rule wants the chapter's own name or address from the settings, never a fixed one. (inferred from the code: events/frontend/app.js:2349)
- UI-18 · Success and warning messages ("Refreshed.", "Attendance recorded.", "Event created.", the website warning above) are written into a bar on the page and vanish after eight seconds. The bridge catches only the error kind (`ev__notice--error`), so the warning kind (`ev__notice--warn`) stays on the page, where it is missed. The rule wants every warning in a pop-up and a plain success on the pressed button. (inferred from the code: events/frontend/app.js:60-76, events/frontend/index.html:49)
- UI-9 · The list's top bar shows three separate buttons, **+ New event**, **Reports** and **Refresh**. The rule wants one main button and the rest under **Other Actions ▾**. (inferred from the code: events/frontend/index.html:68-72)
- UI-5 · The toolbar runs Show filter, count, then the buttons, while the search box sits in the old page header above it. The rule's order is the filters, then Search, then the View or Edit button, all in the grid's own toolbar. (inferred from the code: events/frontend/index.html:33-36, 53-73)
- UI-29 · A filter or search that finds nothing says only "No events match." It does not name the search or the filter and offers no **Clear search** or **Clear filters**. (inferred from the code: events/frontend/index.html:92)
- UI-29 · A failed request shows "Request failed (500)" or the server's raw text. The rule wants what happened, what to do, and a reference, never technical detail. A failed first load leaves the page empty with no **Try again**. (inferred from the code: events/frontend/app.js:48, 2363-2365)
- UI-32 · The When column reads "Dec 9 · 2:00 PM - 3:30 PM | WEBINAR": no year, no day of the week, and no time zone. The rule wants "Wed, Dec 9, 2026" and a time zone on events. (inferred from the code: events/frontend/app.js:80-83, events/service.py:104-113)
- UI-22 · The list is read with a limit of 500 events, and the count "N of M events" counts only what was read, so a larger calendar would be cut short without saying so. The rule wants the whole list and a count of the whole list. (inferred from the code: events/service.py:881-896, events/frontend/app.js:226-227)
- UI-31 · The search box is the page's own, not the shared grid search: no highlighting, no Clear button, no chips for the Show filter. Choice 19 defers this to the screen's conversion; listed so phase 6 knows the work. (inferred from the code: events/frontend/app.js:107-125, 2300-2302)
- UI-30 · Opening an event swaps panels on the same page. The address does not change, the browser's Back does not return to the list, and the tab title still reads "Event Administration" rather than "Event name · Event Administration". The page draws its own "← All events" button instead of the shared "← Back to …". (inferred from the code: events/frontend/app.js:250-269, events/frontend/index.html:134)

### An event's page (`/events/`, after choosing an event)

- UI-25 · The Overview tab is every field of the editor, in the editor's order, read-only. The rule wants a designed View screen for the Event record: a header with name, status chip and key facts, combined fields, *Always shown* and *Shown when filled* markings written in `events/CLAUDE.md`, and the field check. (inferred from the code: events/frontend/app.js:445-534, events/frontend/index.html:163-195)
- UI-24 · On the Overview, each label sits beside its value in a two-column grid, and an empty value reads "—". The rule wants the small grey label above a strong value, and "Not set" in pale italics. (inferred from the code: events/frontend/styles.css:83-86, events/frontend/app.js:328-364)
- UI-21 · The Overview's labels use the class `ev__fact-key`, which the shared copy script does not recognise as a label, so a double-click on a label does not copy its value. Choice 23 gives such screens their labels at conversion; listed so phase 6 knows the work. (inferred from the code: events/frontend/app.js:407-408)
- UI-16 · Topics, chapters, teams, partners and funders are shown as one line joined by commas. The rule wants one per line when there are three or more. (inferred from the code: events/frontend/app.js:345, 501)
- UI-32 · Dates on the Overview and in the Emails column are formatted by hand with `toLocaleDateString` and `toLocaleTimeString`, so they follow the browser rather than the member's chosen format. (inferred from the code: events/frontend/app.js:395-402, 595)
- UI-9 · The top of the page shows **Edit**, **Create / sync Zoom event**, **Add recording** and the gold **Promote this event** as separate buttons, with only **Cancel event** under **Other actions ▾**. The rule wants one main button and every other action in the drop-down list. It is also unclear which is the main action: Promote is gold and Edit is not. (inferred from the code: events/frontend/index.html:136-150)
- UI-10 · **Create / sync Zoom event** asks for confirmation by writing "Click the Zoom button again to go ahead" on the page; the second click within a minute goes ahead. The rule wants a confirmation pop-up naming the action. (inferred from the code: events/frontend/app.js:2156-2166)
- UI-34 · **Other actions ▾** opens with a click but its items cannot be moved through with the arrow keys. The rule wants Enter or Space to open, arrows to move, Escape to close. (inferred from the code: events/frontend/app.js:2256-2270)
- UI-36 · The first tab is named **Overview**, not **Details**. The open tab is not part of the page's address (only a feedback link sets one), so reloading lands on Overview. No tab shows a count, such as "Registrants 12". The tab bar is not kept in view while the tab scrolls. The tabs carry no `role="tab"` or `aria-selected`. (inferred from the code: events/frontend/index.html:153-161, events/frontend/app.js:271-280, events/frontend/styles.css:67-71)

### Registrants tab

- UI-14 · Each registrant's email address is plain text. The rule wants every email address on a staff page to open the composer. (inferred from the code: events/frontend/app.js:567)
- UI-20 · The row buttons **Attended**, **No-show** and **Cancel** are white with a thin grey outline on a white row. The rule wants a pale navy fill that stands out from the background. (inferred from the code: events/frontend/styles.css:128-130, events/frontend/app.js:774-781)
- UI-10 · **Cancel** in a row cancels the registration at once, with no question, and a waiting-list person is promoted into the seat. The rule wants a confirmation pop-up for an action that gives a seat away. (inferred from the code: events/frontend/app.js:580-582, 842-850)
- UI-9 · Three action buttons per row, rather than the row's main action and **Other Actions ▾**. (inferred from the code: events/frontend/app.js:573-583)

### Check-in tab

- UI-4 · The check-in column is capped at 34rem wide. The rule allows no width cap on a page or panel, even one sized for a phone at the door. (inferred from the code: events/frontend/styles.css:133)
- UI-29 · An empty roster or a search that finds no one shows nothing at all, a blank area. The rule wants a plain line saying so. (inferred from the code: events/frontend/app.js:783-807)

### Follow-up tab

- UI-27 · Each card names the internal template ("Template EventReminder") and the stored statuses, and the tab's note names switches and integrations ("Events, Gmail sync and the shared mailbox are all needed"). The rule wants the member's words, with no internal names. (inferred from the code: events/frontend/app.js:620-633, 656-657)
- UI-10 · **Send** asks for confirmation by previewing and writing "Click Send to N again to send it" in the page bar (a warning, so the bridge does not raise it). The rule wants a confirmation pop-up naming the count, with Cancel on the right. (inferred from the code: events/frontend/app.js:732-745)
- UI-18 · Problems on a card (the attendance warning, send errors, a failed preview) are written inside the card in red, with the class `ev__fu-error`, which the bridge does not recognise. They stay on the page where they are missed. (inferred from the code: events/frontend/app.js:681-686, 710-715, 730)
- UI-16 · "Goes to Registered, Attended" and "Skipped: 2 no email, 1 opted out, 3 cancelled" are comma-joined runs. (inferred from the code: events/frontend/app.js:656, 707)
- UI-7 · A paragraph of explanation sits under the tab before the cards. (inferred from the code: events/frontend/index.html:234, events/frontend/app.js:633)

### Campaigns tab

- UI-7 · A purpose paragraph sits under the tab ("Each campaign that promotes this event, with how many people it reached …"). (inferred from the code: events/frontend/index.html:249-251)
- UI-9 · The counts (Reached, Registered, Attended) are buttons styled as underlined links. The rule wants an action to look like a button. (inferred from the code: events/frontend/styles.css:341-342, events/frontend/app.js:983)
- UI-14 · Email addresses in the people list under the grid are plain text. (inferred from the code: events/frontend/app.js:1037)
- UI-29 · The empty-state line tells the member to use a button "at the top of the page" rather than offering it. (inferred from the code: events/frontend/index.html:267-268)

### Programme reports (`/events/`, Reports)

- UI-11 · **From** and **To** are the browser's own date boxes. The rule wants the shared date control. (inferred from the code: events/frontend/index.html:105-106)
- UI-32 · The conversion grid shows dates as "2026-12-09", cut from a UTC stamp, so an evening event can show the next day's date. (inferred from the code: events/frontend/app.js:1679-1681)
- UI-7 · An explanation paragraph sits under "Attendee → client conversion". (inferred from the code: events/frontend/index.html:115-119)
- ~~UI-4 · That paragraph is capped at 60ch. (inferred from the code: events/frontend/styles.css:278)~~ Struck: ruled by question 4 (Doug, 12-10-26, option A): a block of running text may be held to about 75 characters a line; never a field, grid or panel.
- UI-30 · Reports opens as a panel swap with its own "← All events" button, outside the shared Back. (inferred from the code: events/frontend/index.html:100-102)

### The page's own pop-up (all of Event Administration's pop-ups)

One hand-built pop-up serves every action. Choice 8 keeps its look until the screen is converted; the ways it fails are listed so phase 6 knows the work.

- UI-18 · It has an × in its corner. The rule closes a pop-up only by a button. (inferred from the code: events/frontend/index.html:280)
- UI-18 · **Cancel** sits to the left of the action button. The rule wants Cancel or Close rightmost, in grey. (inferred from the code: events/frontend/index.html:285-286)
- UI-28 · Escape, Cancel and × close the event editor at once, losing everything typed, without "Discard your changes?". (inferred from the code: events/frontend/app.js:1068, 2314-2323)
- UI-34 · Opening the pop-up does not move the keyboard into it, the keyboard can wander behind it, and closing does not return to the button that opened it. (inferred from the code: events/frontend/app.js:1048-1068)
- UI-18 · The small pop-ups (Add registrant, Add walk-in, Recording, Cancel event) open at 48rem, not about 90% of the window. (inferred from the code: events/frontend/styles.css:156-157)

### New event and Edit event pop-up

- UI-28 · The title is required but its label does not say *Required*; checking happens only on **Save**; nothing typed is kept as a draft; and the whole form is sent, not only the changed fields. (inferred from the code: events/frontend/app.js:1072-1170, 1586-1619, 2039-2089)
- UI-27 · The Presenters group, on a CRM without them, says "Presenters need the CEventPresenter record type in this CRM — see the Events CRM handoff." The rule wants no internal names. (inferred from the code: events/frontend/app.js:1717)
- UI-10 · Removing a presenter asks "Remove … from this event?" in place, with **Yes** and **No**. The rule wants a pop-up question (here, in the pop-up's foot, since a form pop-up is already open) with a named action, never a bare Yes. (inferred from the code: events/frontend/app.js:1827-1843)
- UI-18 · Presenter moves, saves and photo uploads report in the editor's foot with "Already first.", "Presenter saved." and similar; a plain success belongs on the pressed button. Status lines are deferred by choice 7; listed so phase 6 knows the work. (inferred from the code: events/frontend/app.js:1815, 1839, 1948)
- UI-16 · The read-only Partners or Funders note joins the names with commas. (inferred from the code: events/frontend/app.js:1455-1459)
- UI-27 · The partner picker's note on a limited role says "Your CRM role cannot list partners". The rule wants the member's words and who can grant it. (inferred from the code: events/frontend/app.js:1457-1459)
- Pass in doubt · Start, Registration closes and Display from use the shared date control (UI-11); the description, syllabus and presenter biography use the shared rich-text editor (UI-12). (inferred from the code: events/frontend/app.js:1132-1152, 1924)

### Cancel event pop-up

- UI-18 · The way back, **Keep the event**, sits to the left of **Cancel the event**. The rule wants the way back rightmost and grey. (inferred from the code: events/frontend/app.js:2228, events/frontend/index.html:285-286)
- UI-18 · **Cancel the event** cannot be undone but is drawn as the gold main button, not red. Choice 10 makes danger actions red. (inferred from the code: events/frontend/index.html:286, events/frontend/app.js:2228)
- UI-27 · The question names the internal template: "All 12 are sent the EventCancelled email." (inferred from the code: events/frontend/app.js:2211)
- UI-18 · The refusal and the result pop-ups have two closing buttons, **Close** (the action slot) and **Cancel**. The rule wants one way back. The Promote result has **Done** beside **Cancel** in the same way. (inferred from the code: events/frontend/app.js:2194-2197, 2233-2253, 958-959)
- UI-32 · The result says "3 email(s) sent". The rule wants the noun singular or plural as needed. (inferred from the code: events/frontend/app.js:2239)

### Add registrant and Add walk-in pop-up

- UI-28 · First name is required but not marked *Required*; Email's help line says "they cannot become a CRM contact", an internal word. (inferred from the code: events/frontend/app.js:2093-2103)

### Hidden buttons

- UI-8 · **Website preview** and **Email templates** sit in the old page's "Signed in as" corner, which the shared header folds away whole, so both buttons disappear. Neither is marked to move into the menu. Listed under Shared pieces too, as the cause. (inferred from the code: events/frontend/index.html:37-46, frontend/shared/header.js:523-527)
- Pass in doubt · **Promote this event**, **Other actions ▾** and the Campaigns, Feedback and History tabs are hidden while their feature switch is off. Read as "left out by design" for a switched-off feature, not as a permission; see Questions. (inferred from the code: events/frontend/app.js:2332-2336)

## Website preview (`/events/preview.html`) and Event page preview (`/events/preview-event.html`)

Staff pages, opened from Event Administration.

- UI-1 · Neither page loads `busy.js`, so a button press shows no spinner and the page shows no *Loading…* pill. (inferred from the code: events/frontend/preview.html:1-102, events/frontend/preview-event.html:1-78)
- UI-2 · Neither page loads `textsize.js`, so it ignores the member's text size. Because the shared header looks for `textsize.js`, neither page gets the shared header, menu or Help either (UI-30). (inferred from the code: events/frontend/preview.html:1-14, frontend/shared/header.js:5-6)
- UI-3 · Neither page carries `<meta name="cbm-org">`. (inferred from the code: events/frontend/preview.html:3-12, events/frontend/preview-event.html:3-8)
- UI-27 · The explanation under the bar is out of date and full of internal names: `wp-plugin/cbm-events/`, "the WordPress plugin will ship", Elementor, "Phase 4 and not built yet", `CEventRegistration`. The plugin was struck on 2026-09-11. (inferred from the code: events/frontend/preview.html:34-48, events/frontend/preview-event.html:28-37, 37-44)
- UI-7 · A long explanatory paragraph sits under each page's title bar. (inferred from the code: events/frontend/preview.html:34, events/frontend/preview-event.html:28)
- UI-27 · Messages name a setting and use developer words: "The public API is not switched on for this deployment (EVENTS_PUBLIC_API).", "which is the publish gate working", "The plugin renderer did not load (/events-plugin/cbm-events.js)". (inferred from the code: events/frontend/preview.js:28-31, 139-145, events/frontend/preview-event.js:59-65)
- UI-29 · A preview registration that succeeds prints the raw server answer: "Registered. {"status":…}". (inferred from the code: events/frontend/preview-event.js:151)
- UI-18 · Clicking a recording's play button writes "Play would open: …" into the page's info bar, which the bridge does not raise. (inferred from the code: events/frontend/preview.js:84-88)
- UI-9 · "← Back to the calendar" on the event page preview is a plain link in the bar, outside the shared Back. Navigation, so allowed as a link, but not the shared "← Back to …". (inferred from the code: events/frontend/preview-event.html:25)
- Pass in doubt · The **Width** choice caps the stage deliberately to compare device widths (UI-4); read as a tool, not a page cap. (inferred from the code: events/frontend/preview.js:122-133)

## The public webinars page (`/webinars/`)

Public page: UI-2, UI-14, UI-21, UI-22 to UI-25 and UI-30 do not apply.

- UI-27 · The empty calendar says "No upcoming webinars are scheduled right now. Check back soon!" The rule bans exclamation marks. (inferred from the code: wp-plugin/cbm-events/assets/cbm-events.js:156)
- UI-27 · The presenting invitation reads "please reach out. We'd love to connect." and the button "Contact Us Today": filler and marketing words. Its wording was carried over from the marketing site, which is why it is listed with a question. (inferred from the code: events/public_frontend/index.html:116-121)
- ~~UI-8 · A full event's **Sign Up** is replaced by a disabled **Registration closed** button when registration has closed. The rule wants the button active, with a pop-up saying why. (inferred from the code: wp-plugin/cbm-events/assets/cbm-events.js:202-204)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- UI-34 · A recording's title opens the recording on a click but is a plain `div`, not a button or link, so a keyboard user cannot reach it. (The thumbnail beside it is a button.) (inferred from the code: wp-plugin/cbm-events/assets/cbm-events.js:524-527)
- ~~UI-32 · The calendar's time line has no time zone ("2:00 PM - 3:30 PM | WEBINAR"), and the recordings' dates are upper-case ("DEC 9, 2026"). The rule wants the zone on events. (inferred from the code: events/service.py:104-113, 654)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- ~~UI-4 · The presenting invitation's paragraphs are capped at 70ch. See Questions. (inferred from the code: events/public_frontend/public.css:226)~~ Struck: ruled by question 4 (Doug, 12-10-26, option A): a block of running text may be held to about 75 characters a line; never a field, grid or panel.
- Pass in doubt · `busy.js` loads first (UI-1) and the page carries the `cbm-org` meta tag (UI-3). Error messages use the `--error` class, which the bridge raises as a pop-up (UI-18). (inferred from the code: events/public_frontend/index.html:5, 122, events/public_frontend/public.js:22-28)
- Not checked on screen: `/webinars/` answers the raw JSON `{"detail":"Not found"}` on the local copy (switched off). UI-29: a visitor sees raw text, not a page. (seen on screen)

### The calendar's Sign Up pop-up (`/webinars/`, Sign Up)

This pop-up is drawn by the website's own renderer, whose look is copied from the marketing site. See Questions.

- ~~UI-18 · It has an × in its corner. (inferred from the code: wp-plugin/cbm-events/assets/cbm-events.js:252-255)~~ Struck: ruled by question 23 (Doug, 12-10-26, option B): the copied Sign Up pop-up keeps the marketing site's look and behaviour, a recorded exception to UI-18.
- ~~UI-18 · A click outside it closes it, losing what was typed. (inferred from the code: wp-plugin/cbm-events/assets/cbm-events.js:428-430)~~ Struck: ruled by question 23 (Doug, 12-10-26, option B): the copied Sign Up pop-up keeps the marketing site's look and behaviour, a recorded exception to UI-18.
- ~~UI-18 · It has no **Cancel** or **Close** button at its foot; the only ways out are the × and Escape. (inferred from the code: wp-plugin/cbm-events/assets/cbm-events.js:352-358)~~ Struck: ruled by question 23 (Doug, 12-10-26, option B): the copied Sign Up pop-up keeps the marketing site's look and behaviour, a recorded exception to UI-18.
- UI-27 · Success reads "You're registered! Check your email for the confirmation." Choice 38 removed the exclamation mark from the public forms' thank-you but not here. (inferred from the code: wp-plugin/cbm-events/assets/cbm-events.js:464) Under question 23 this is the marketing site's component: raise it there, never fix it only in the copy.
- UI-28 · Required fields (First Name, Email) are not marked *Required*. (inferred from the code: wp-plugin/cbm-events/assets/cbm-events.js:275-293) Under question 23 this is the marketing site's component: raise it there, never fix it only in the copy.
- UI-34 · Opening it moves focus to the first field, but the keyboard is not kept inside it and is not returned to the Sign Up button on close. (inferred from the code: wp-plugin/cbm-events/assets/cbm-events.js:389-433) Under question 23 this is the marketing site's component: raise it there, never fix it only in the copy.
- UI-29 · A failure with no message reads "Something went wrong. Please try again." with no reference to copy. (inferred from the code: wp-plugin/cbm-events/assets/cbm-events.js:472-475) Under question 23 this is the marketing site's component: raise it there, never fix it only in the copy.

## One event's public page (`/webinars/{slug}`)

- UI-29 · An unknown or unpublished event, or a CRM that does not answer, returns the browser a bare JSON line, `{"detail":"Event not found."}`, with no page, no way back and no **Try again**. The application has no handler that turns such an error into a page. (inferred from the code: events/pages.py:235-238, 228-232)
- UI-27 · A mistyped email address comes back in the server's words, such as "email: value is not a valid email address: …", naming the internal field. This is the shared form handler, so every public form shows the same. (inferred from the code: core/app.py:215-218, events/public_frontend/event.js:181-184)
- ~~UI-32 · The date line reads "26 September 2026 · 2:00 PM - 3:00 PM | WEBINAR": no day of the week, no time zone, and not the default "Sat, Sep 26, 2026". Drawn by the shared event body (see Shared pieces). (inferred from the code: frontend/shared/event-body.js:51-57)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- UI-28 · First name and Email are required but not marked *Required*. (inferred from the code: events/public_frontend/event.html:66-72)
- Pass in doubt · After a successful registration the fields and the button are locked. UI-8 allows a disable only while sending; the lock follows Doug's ruling of 10-19-26 recorded in the renderer. See Questions. (inferred from the code: events/public_frontend/event.js:194-198)
- Pass in doubt · Problems use `pub__result--error`, which the bridge raises as a pop-up (UI-18). (inferred from the code: events/public_frontend/event.js:162-169)

## The cancel page (`/api/events/registrations/{token}/cancel`)

- ~~UI-18 · The button reads "Yes, cancel it" or "Yes, leave the waiting list". The rule names an action by what it does, never starting from a bare Yes: *Cancel my registration*, *Leave the waiting list*. (inferred from the code: events/public.py:393-401)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- Pass in doubt · The page works with no script, carries the `cbm-org` meta tag and names the event; the 70ch cap on its paragraph is the same question as above. (inferred from the code: events/public_frontend/cancel.html:5, events/public_frontend/public.css:135)

## Event registration (`forms/event_registration`)

The package has no page of its own; its page is the event page and the Sign Up pop-up above, and its messages come through `events/public.py`. Nothing further found beyond the lines above.

## Chapter News (`/news/`)

### The news grid (`/news/`)

- UI-5 · The toolbar has one **Filter** button that opens a panel of checkboxes and date boxes above the grid. The rule wants one drop-down list per filter, then Search, then View or Edit. (inferred from the code: news/frontend/index.html:41-65, news/frontend/app.js:315-340)
- UI-11 · The panel's **From** and **To** publish dates are the browser's own date boxes. (inferred from the code: news/frontend/app.js:302-314)
- UI-9 · The drop-down list is labelled **Actions ▾**, not **Other Actions ▾**. (seen on screen; code: news/frontend/index.html:53, 93)
- UI-18 · Every result and refusal ("Select a news item in the grid first …", "… is published.", "Not changed: …", the test digest's result) is written into a line above the grid, with the classes `nw__msg` and `nw__msg--bad`, which the bridge does not recognise. They stay on the page. (inferred from the code: news/frontend/app.js:779-783, news/frontend/index.html:76)
- UI-10 · **Withdraw…** asks for confirmation in a red bar drawn above the grid, not in a pop-up. (inferred from the code: news/frontend/index.html:71-75, news/frontend/app.js:436-450)
- Pass in doubt · In that bar the way back, **Keep it**, is grey and rightmost, and **Withdraw** is red, as UI-18 and choice 10 want; only its place fails (above). (inferred from the code: news/frontend/index.html:73-74)
- UI-16 · The Audience column joins team names with commas. (inferred from the code: news/frontend/app.js:244)
- UI-32 · Dates in the grid are formatted by hand with `toLocaleString` and leave out the year for this year ("Dec 9, 2:30 PM"). The date filter's chip shows "Published from 2026-12-01". (inferred from the code: news/frontend/app.js:133-139, 364-367)
- UI-6 · Status pills use purple for Expired and red for Withdrawn. Purple means the staff work queue and red overdue or at risk. (inferred from the code: news/frontend/app.js:104-105)
- UI-31 · The filters are kept in the browser's storage, not the member's memory on the server, so they do not follow the member to another computer. (inferred from the code: news/frontend/app.js:124-131)
- UI-29 · A failed load writes "The news could not be read: the server answered 500." with no **Try again**. (inferred from the code: news/frontend/app.js:276-279, 28)
- Pass in doubt · The empty and nothing-found lines name the way forward (UI-29), and the grid uses the shared grid (UI-5). (inferred from the code: news/frontend/app.js:217-224, 262-264)
- Seen as Admin with no news on the local copy: the empty grid says "No news yet. Choose Create to write the first item.", which passes UI-29. UI-31: the active filter shows as a chip, "Withdrawn hidden ×", which passes. Not checked: Create, Edit, Withdraw and the item pop-ups, because each changes news. (seen on screen)

### A news item's View screen (`/news/#{id}`)

- UI-25 · It is a reading screen built on purpose: header, pills, facts, the item as members see it, the read report. Its *Always shown* and *Shown when filled* markings are not written down (there is no `news/CLAUDE.md`), and no field check exists. (inferred from the code: news/frontend/index.html:84-127, news/frontend/app.js:832-864)
- UI-6 · The Pinned importance pill is amber. The rule makes pinned navy. (inferred from the code: news/frontend/app.js:838)
- UI-16 · The Audience fact joins team names with commas. (inferred from the code: news/frontend/app.js:843)
- UI-30 · Opening an item replaces the address's hash rather than adding a step, so the browser's Back leaves Chapter News instead of returning to the grid. The tab title reads "Title — Chapter News" rather than "Title · Chapter News". (inferred from the code: news/frontend/app.js:863, 873)
- UI-29 · When the read report fails, it says "Who has read it could not be read: …" with the server's text and no **Try again**. (inferred from the code: news/frontend/app.js:771-774)
- UI-9 · **Actions ▾** again, not **Other Actions ▾**. (inferred from the code: news/frontend/index.html:93)

### New, Edit and Duplicate news item pop-up

Choice 8 keeps the pop-up's look until conversion; listed so phase 6 knows the work.

- UI-18 · It has an × in its corner. (inferred from the code: news/frontend/index.html:137)
- UI-18 · **Cancel** is the leftmost button, before **Save draft** and **Publish**. The rule wants Cancel rightmost, in grey. (inferred from the code: news/frontend/index.html:205-210)
- UI-18 · "Close and lose them?" appears in a bar above the foot while the foot's buttons stay. The rule wants the question in the foot in place of its buttons. (inferred from the code: news/frontend/index.html:199-203)
- UI-28 · Title is marked with a red asterisk, not the word *Required*. Help for Summary, Audience and the dates is squeezed into the label line, not one short line under the field. (inferred from the code: news/frontend/index.html:144-147, 154, 169-170)
- UI-28 · Nothing typed is kept as a draft, and a problem is shown only in the foot, not under its field. (inferred from the code: news/frontend/app.js:665-686)
- Pass in doubt · The body uses the shared rich-text editor (UI-12), the dates the shared date control (UI-11), the keyboard is held inside and Escape asks before losing changes (UI-34, UI-28). (inferred from the code: news/frontend/app.js:523-529, 556-558, 650-663)

### When Chapter News cannot open (`/news/`)

- UI-27 · On a CRM without the news record types, the page tells the member to "apply cchapternews-entities-crm-handoff.md", an internal file name. (inferred from the code: news/frontend/app.js:904-905)
- UI-29 · The whole-page failure offers only "Return to the sign-in page". The rule wants **Try again**, **Home** and a reference to copy. (inferred from the code: news/frontend/index.html:32-35, news/frontend/app.js:964-967)

## Marketing Management (`/campaigns/`)

### Across the whole application

- UI-18: The application's own pop-up has an × in its corner. The rule wants a pop-up closed only by its buttons. (inferred from the code: campaigns/frontend/index.html:886, campaigns/frontend/app.js:152)
- UI-18: The pop-up's foot puts Cancel to the left of the action button. Cancel or Close is the rightmost button. (inferred from the code: campaigns/frontend/index.html:889-893)
- UI-18: Every yes-or-no question from `ask()` gets a bare "OK" button unless the caller names it. Action buttons are named by what they do. (inferred from the code: campaigns/frontend/app.js:144)
- UI-18: A pop-up with nothing to save hides its action button and keeps a button reading "Cancel", where nothing would be lost. It should read Close. Seen on the fit score's reasons, the old lead pop-up, a conversation, and the bulk result. (inferred from the code: campaigns/frontend/app.js:114, campaigns/frontend/app.js:1781, campaigns/frontend/app.js:2552)
- UI-18: The pop-up has no Escape and no Enter handling, and does not move the keyboard into itself or back to the opening button. The rule wants Escape to cancel and Enter to run the main action. (inferred from the code: campaigns/frontend/app.js:108-157)
- UI-18: The pop-up is at most 64rem wide whatever its content. The rule wants about 90% of the window for a form pop-up. (inferred from the code: campaigns/frontend/styles.css:81)
- UI-18: Warnings go to a coloured line at the top of the page (`cm__notice--warn`), which the bridge does not catch. Every "Build the list first", "Choose a list first", "Tick at least one lead first", "This is the last page" and every refusal of the lead's page buttons lands there. The rule wants a message pop-up. (seen on screen; code: campaigns/frontend/app.js:44-49)
- UI-18: Successes ("Saved.", "Moved to Running.", "List built: 40 planned…") are written into the same line. A plain success belongs on the pressed button; a success that carries counts or skips is a message. Choice 7 defers this. (inferred from the code: campaigns/frontend/app.js:44-49, campaigns/frontend/app.js:532)
- UI-29: A failed request with no reason from the server shows "Request failed (500)". The rule wants plain words and a reference, never technical detail. (inferred from the code: campaigns/frontend/app.js:71)
- UI-27: Switched-off features name their setting keys: "CAMPAIGNS_ENABLED at /setup", "CAMPAIGNS_CALLS at /setup", "CAMPAIGNS_EMAIL at /setup", "CAMPAIGNS_SMS at /setup". The rule bans setting and switch names in screen text. (seen on screen; code: campaigns/frontend/app.js:2808, campaigns/frontend/app.js:2735, campaigns/frontend/app.js:807, campaigns/frontend/app.js:982, campaigns/frontend/app.js:1053)
- UI-27: The "This record is open in another tab" screen tells the member to read the browser console for "record lock yielded". That is technical detail. (inferred from the code: campaigns/frontend/index.html:57)
- UI-27: Messages are strung together with asides set off by dashes (about 67 in `app.js` alone: "Build the list first — there is nobody on it."). The rule bans dash asides. (inferred from the code: campaigns/frontend/app.js:922, campaigns/frontend/app.js:1007)
- UI-32: Counts are written "row(s)", "text(s)", "lead(s)". The rule wants the noun singular or plural as needed. (inferred from the code: campaigns/frontend/app.js:984, campaigns/frontend/app.js:2709, campaigns/frontend/imports.js:168, campaigns/frontend/imports.js:532)
- UI-32: Dates are formatted by hand with `toLocaleDateString` and `toLocaleString`, in the browser's own style (a bare date reads "12/9/2026"). The rule wants the shared formats, `Dec 9, 2026`. Choice 26 defers this to conversion. (inferred from the code: campaigns/frontend/app.js:36-41, campaigns/frontend/calls.js:25-29, campaigns/frontend/list-members.js:42-51)
- UI-6: The application draws its own cards (`cm__card` with an `h3`), not the shared panel standard's navy head band. (inferred from the code: campaigns/frontend/styles.css, campaigns/frontend/index.html:88-124)
- UI-20: Row and card buttons (`cm__rowbtn`) are white with a thin grey border on a white card, so their fill does not stand out from the background. (inferred from the code: campaigns/frontend/styles.css:77)
- UI-34: Badges, tile labels, reach chips and keyboard hints use 0.74 to 0.78rem text, about 12 pixels. No text may be smaller than 13 pixels at Standard size. (inferred from the code: campaigns/frontend/styles.css:45, campaigns/frontend/styles.css:69, campaigns/frontend/styles.css:158, campaigns/frontend/listview.css:15)
- UI-30: A campaign, a lead, a list's members and a contact each open in a browser tab of their own (`cbm-rec-campaigns-<id>`, `cbm-lead-<id>`, `cbm-list-<id>`, `cbm-contact-<id>`). Inside an application pages open in the same tab with ← Back to …; only engagement records have their own tab. (inferred from the code: campaigns/frontend/app.js:385, campaigns/frontend/app.js:1696, campaigns/frontend/listview.js:34, campaigns/frontend/list-members.js:158-159) Stands as a failure by question 7 (Doug, 12-10-26): only engagement records keep their own tab, so the tab locks go.
- UI-8: A signed-in caller outside the Marketing Admin Team sees only the Calls tab; the other five tabs are hidden. A hidden control reads as a bug; the rule wants the tab shown and a pop-up saying who it is for. (inferred from the code: campaigns/frontend/app.js:2817)
- UI-18 and UI-36: The switched-off warning stays on the page after the member moves on. "Campaign lists are switched off on this deployment (Campaign lists at /setup)." appeared on the Lists tab, and the Campaigns grid stayed in view under it. "Campaign calls are switched off… (CAMPAIGNS_CALLS at /setup)" then stayed on the Review and Imports tabs. (seen on screen)
- UI-30: The header carries a **Portal** button beside Email templates, a second way home under another name. The rule wants **Home** only, in the header. (seen on screen)
- UI-30: The top-left button reads "← Back to Email templates", the last page visited (Shared pieces 17a). (seen on screen)
- UI-27: The Leads paragraph promises "The counts across the top are filters", but no counts show at the top on this system. (seen on screen)

### Leads tab (`/campaigns/#prospects`)

- UI-7: A purpose sentence sits above the grid ("Every lead, searched and counted by the CRM a page at a time…"). (seen on screen; code: campaigns/frontend/index.html:520, campaigns/frontend/app.js:1574)
- UI-11: "Arrived from" and "to" are raw browser date boxes. The rule wants `CBMDateTime`. (inferred from the code: campaigns/frontend/index.html:542-543)
- UI-22: The grid pages 50 rows at a time with ‹ Previous and Next › buttons and a "1–50 of 812 leads" count. Grids scroll; one this size loads more as the member scrolls. (seen on screen; code: campaigns/frontend/index.html:561-565, campaigns/frontend/app.js:1684-1689)
- UI-23: The tick column, "Select this page", "Select all N matching" and the bulk bar are the page's own. Selection is part of the shared grid, with Shift-click and Ctrl-click, a heading box with a dash, and a footer count. (inferred from the code: campaigns/frontend/app.js:1691-1725)
- UI-23: The Disqualify and Do Not Contact warning does not list the rows' names, and the result keeps no failed rows selected for a retry. (inferred from the code: campaigns/frontend/app.js:1735-1768)
- UI-16: The bulk result lists up to 12 skipped or failed leads in one run joined by " · ". One item per line. (inferred from the code: campaigns/frontend/app.js:1760-1761)
- UI-9: "Select all N matching" and "Clear selection" are actions drawn as underlined link text. (inferred from the code: campaigns/frontend/index.html:554, campaigns/frontend/index.html:559, campaigns/frontend/styles.css:144)
- UI-9: The fit score in the grid is a link that opens a pop-up. An action is a button. (inferred from the code: campaigns/frontend/app.js:1773-1782)
- ~~UI-8: Assign to…, More filters and AI research… are hidden until the server says the ladder or AI research is available. (inferred from the code: campaigns/frontend/index.html:537, campaigns/frontend/index.html:555, campaigns/frontend/index.html:558, campaigns/frontend/app.js:2139)~~ Struck: ruled by question 2 (Doug, 12-10-26, option A): an action whose feature is switched off, or whose CRM field does not exist, is left out by design.
- UI-31: Batch, ZIP or city and Fit at least are typed text filters, and the ladder's counts across the top act as filters too. Filters are drop-down lists, one per filter, with an active filter shown as a chip. (inferred from the code: campaigns/frontend/index.html:534-548, campaigns/frontend/app.js:1590-1612)
- UI-5: The toolbar puts the search box before the filters. The ruled order is filters, then Search, then the View or Edit button. (seen on screen; code: campaigns/frontend/index.html:529-551)
- UI-27: The Fit heading's tooltip says "The free pass's fit score". "Free pass" is an internal word. (inferred from the code: campaigns/frontend/app.js:1643)
- UI-30: Opening a lead opens it in a tab of its own. (inferred from the code: campaigns/frontend/app.js:1696)

#### Disqualify / Do Not Contact / Assign pop-ups (from the bulk bar)

- UI-18: After the run the pop-up hides its main button and leaves "Cancel" as the only way out, with the result written in a hint line in the body. The way out should read Close, and a result with failures is a message naming each failed row. (inferred from the code: campaigns/frontend/app.js:1762, campaigns/frontend/app.js:1839)

#### Lead pop-up without the ladder (Leads row, old shape)

- UI-25: A lead without the ladder opens as a pop-up listing nineteen fields in a fixed order, "—" for every empty one. A record needs a designed View screen. Listed again under the lead's page. (inferred from the code: campaigns/frontend/app.js:2175-2207)
- UI-8: The four review buttons are always shown, as the rule wants, but a refusal writes into the page's warning line and the pop-up's foot at once. (inferred from the code: campaigns/frontend/app.js:2622)

### The lead's page (`/campaigns/lead/{id}`)

- UI-25: The lead has no designed View screen. Its facts are an arbitrary list under "What we know", "Where it came from" and "Notes", each empty one "—". (inferred from the code: campaigns/frontend/app.js:2286-2345)
- UI-28: Every fact under "What we know" is an input that saves itself on Enter or on leaving the box. The rule says nothing reaches a record without pressing Save, in an Edit pop-up. (inferred from the code: campaigns/frontend/app.js:2228-2273)
- UI-13: Street, City, State and ZIP are four separate inline boxes with no address-paste. (inferred from the code: campaigns/frontend/app.js:2300-2303)
- UI-28: A phone typed into the Phone box is not tidied to `(216) 555-0123`, and an email is not lower-cased. (inferred from the code: campaigns/frontend/app.js:2307-2308)
- UI-9: Six action buttons sit in a row (Email, Log a call, Set level, Assign, New code, Convert). The rule wants one main button and Other Actions ▾ for the rest. (inferred from the code: campaigns/frontend/index.html:77-84)
- UI-20: Convert is gold twice on one page: in the action row and again in the Replied bar. Gold is only the page's one main action. (inferred from the code: campaigns/frontend/index.html:74, campaigns/frontend/index.html:83)
- UI-18: A button that cannot act (Set level on an Unqualified lead, Email on a lead not assigned to the member, Convert with no email) writes its reason to the page's warning line, which the bridge does not catch. The rule wants a pop-up. (inferred from the code: campaigns/frontend/app.js:2367, campaigns/frontend/app.js:2384, campaigns/frontend/app.js:2401, campaigns/frontend/app.js:2443)
- UI-7: Purpose sentences sit under "What we know", "Conversations" and "Activity". (inferred from the code: campaigns/frontend/index.html:90, campaigns/frontend/index.html:110, campaigns/frontend/index.html:116)
- UI-16: "How we can reach them" joins the three ways into one sentence with semicolons. (inferred from the code: campaigns/frontend/app.js:2284)
- UI-29: A lead that is not found leaves a blank page with an error pop-up, "This lead was not found.". The rule wants the standard words with a button back to the list. (inferred from the code: campaigns/frontend/app.js:2223)
- UI-27: Switched-off outreach names its setting ("Personal outreach to leads at /setup"), and AI research names "the Enrichment Finding record type". (inferred from the code: campaigns/frontend/app.js:2420-2421, campaigns/frontend/app.js:1931)
- UI-30: The page has no ← Back to Leads at its top left. (inferred from the code: campaigns/frontend/index.html:65-85)

#### Set level, Assign, Convert, New code, Log a call pop-ups

- UI-18: Convert and New code ask through `ask()`, whose foot has Cancel left of the action. Cancel is the rightmost button. (inferred from the code: campaigns/frontend/app.js:2402, campaigns/frontend/app.js:2577)
- UI-27: New code offers "Mint a code"; the button's tooltip says "Mint a new personal link code". "Mint" is jargon. (inferred from the code: campaigns/frontend/app.js:2580, campaigns/frontend/index.html:82)

#### A conversation pop-up (Conversations row)

- UI-18: The pop-up has no action, so its one button should read Close, not Cancel. (inferred from the code: campaigns/frontend/app.js:2552)

### Review tab (`/campaigns/#review`)

- UI-7: A long purpose paragraph sits above the grid in both modes. (seen on screen; code: campaigns/frontend/index.html:585, campaigns/frontend/app.js:1850-1851)
- ~~UI-10: Qualify and the contacts Save take the website, email, names and phone typed into boxes inside the grid row. Every action opens a pop-up. See the question below. (seen on screen; code: campaigns/frontend/app.js:2048-2101)~~ Struck: ruled by question 9 (Doug, 12-10-26, option C): Review's row entry is a recorded exception to UI-10, to be written into campaigns/CLAUDE.md.
- UI-11: "Arrived from" and "to" are raw browser date boxes. (seen on screen; code: campaigns/frontend/index.html:594-595)
- UI-22: Previous and Next page buttons, 50 rows a page. (inferred from the code: campaigns/frontend/index.html:610-614)
- UI-23: The tick column and the bulk bar are the page's own, as on Leads. (inferred from the code: campaigns/frontend/app.js:1691-1725)
- ~~UI-8: "Find contacts for Identified leads" is hidden on a CRM without the ladder. (inferred from the code: campaigns/frontend/index.html:583, campaigns/frontend/app.js:1875)~~ Struck: ruled by question 2 (Doug, 12-10-26, option A): an action whose feature is switched off, or whose CRM field does not exist, is left out by design.
- UI-18: Qualify with both boxes empty, a 409 from another reviewer and every AI research answer go to the page's warning or success line. (inferred from the code: campaigns/frontend/app.js:1965-1968, campaigns/frontend/app.js:1938-1942)
- UI-27: The AI research message names an estimated cost in dollars with two decimals and says "the model". Probably fine; flagged for the wording review. (inferred from the code: campaigns/frontend/app.js:1947)

### Campaigns tab (`/campaigns/#campaigns`)

- UI-16: The Partners, Event and Funders cells join their names with commas. (inferred from the code: campaigns/frontend/app.js:353-359, campaigns/frontend/app.js:428)
- UI-31: The count reads "12 of 40" with no noun. The rule wants "12 of 40 campaigns". (inferred from the code: campaigns/frontend/app.js:399)
- UI-30: A campaign opens in its own tab. (inferred from the code: campaigns/frontend/app.js:385-389) Stands as a failure by question 7 (Doug, 12-10-26): only engagement records keep their own tab, so the tab locks go.

#### New campaign pop-up

- UI-28: Required fields are marked with an asterisk ("Channel *", "Name *"). The rule wants the word Required after the label. (inferred from the code: campaigns/frontend/app.js:460-461, campaigns/frontend/app.js:207)
- UI-8: Channels not built yet are disabled in the list ("(a later phase)"). (inferred from the code: campaigns/frontend/app.js:457, campaigns/frontend/app.js:212)
- UI-11: Without lists-only, the long form's Start date and End date are raw browser date boxes. (inferred from the code: campaigns/frontend/app.js:216)

### The campaign record (`/campaigns/record/{id}`)

- UI-25: The campaign has no designed View screen. Overview is a list of label and value pairs in a fixed order, with "—" for empty ones. (inferred from the code: campaigns/frontend/app.js:599-621)
- UI-24: Empty values read "—" rather than "Not set" in pale italics. (inferred from the code: campaigns/frontend/app.js:620)
- UI-36: The first tab is Overview, not Details; no tab shows a count; the open tab is not in the page's address, so a reload returns to Overview. (inferred from the code: campaigns/frontend/index.html:689-696, campaigns/frontend/app.js:1352-1366)
- UI-36: Audience and content and Recipients are hidden unless lists-only is on. A tab left out by design stays out, so this may pass; see the question below. (inferred from the code: campaigns/frontend/app.js:677-678)
- UI-10: Each "Move to …" status button acts at once, with no pop-up. (inferred from the code: campaigns/frontend/app.js:627-633)
- UI-10: The Owner fact is a drop-down with a "Save owner" button inside the facts list. The change belongs in a pop-up. (inferred from the code: campaigns/frontend/app.js:566-594)
- UI-8: The "Move to …" buttons appear only for the moves the server allows now. (inferred from the code: campaigns/frontend/app.js:627)
- UI-30: The page has no ← Back to Campaigns at its top left. (inferred from the code: campaigns/frontend/index.html:673-683)
- UI-29: A campaign that is not found leaves a blank page with an error pop-up, "This campaign was not found.". (inferred from the code: campaigns/frontend/app.js:550)
- UI-7: Purpose sentences sit under Partners, Funders and Events. (inferred from the code: campaigns/frontend/index.html:703, campaigns/frontend/index.html:708, campaigns/frontend/index.html:713)

#### Edit campaign pop-up

- UI-28: Required fields carry an asterisk, Start and End dates are raw date boxes, there is no draft, and Cancel or the × discards typing without asking. (inferred from the code: campaigns/frontend/app.js:207, campaigns/frontend/app.js:216, campaigns/frontend/app.js:117-122)

#### Postcard, email, text and call cards (Overview, or Audience and content)

- UI-10: "Build the list" writes the planned touches at once, with no pop-up. (inferred from the code: campaigns/frontend/app.js:1101-1114, campaigns/frontend/app.js:851-865, campaigns/frontend/app.js:989-1001, campaigns/frontend/app.js:1063-1075)
- UI-10: "Use this list" changes the campaign's audience at once, with no pop-up. (inferred from the code: campaigns/frontend/app.js:770-779)
- UI-8: The rule tick boxes are disabled once the campaign is past Awaiting sign-off. (inferred from the code: campaigns/frontend/app.js:648, campaigns/frontend/app.js:830, campaigns/frontend/app.js:970, campaigns/frontend/app.js:1038)
- UI-8: Mark as sent and Pick the email swap places by mode, each hidden in the other. (inferred from the code: campaigns/frontend/app.js:790-792, campaigns/frontend/app.js:818)
- UI-27: The text card names "the CRM change coutreach-entities-crm-handoff.md § 9", and the counter shows "GSM-7" or "UCS-2". (inferred from the code: campaigns/frontend/app.js:978, campaigns/frontend/app.js:956)
- UI-27: Notes say "the worker picks the run up" and "the worker is mailing". Internal words. (inferred from the code: campaigns/frontend/app.js:650-651, campaigns/frontend/app.js:840)
- UI-27: "Est. cost" is a clipped label. (inferred from the code: campaigns/frontend/app.js:638)
- UI-16: "Who calls: members of A, B, C" and the audience note's skipped reasons joined with semicolons. (inferred from the code: campaigns/frontend/app.js:1051, campaigns/frontend/app.js:715)
- UI-7: A purpose sentence sits under Who this campaign reaches, the postcard rule, the email rule, the text rule and the call rule. (inferred from the code: campaigns/frontend/index.html:720, campaigns/frontend/index.html:735, campaigns/frontend/index.html:752, campaigns/frontend/index.html:769, campaigns/frontend/index.html:789)
- UI-20: Each card's "Sign off and …" is gold among the content. Buttons among the content are compact and never gold. (inferred from the code: campaigns/frontend/index.html:743, campaigns/frontend/index.html:759, campaigns/frontend/index.html:781, campaigns/frontend/index.html:795)
- UI-9: "Open the lists" is styled as a link and opens the Lists tab in another tab. Navigation may stay a link; noted because it opens a second tab of the same application (UI-30). (inferred from the code: campaigns/frontend/index.html:725)

#### Sign off pop-ups and Pick the email

- UI-18: "Pick the email" with no email found shows a "Close" action button beside the foot's own Cancel: two ways out, neither placed rightmost alone. (inferred from the code: campaigns/frontend/app.js:899)

#### Links tab

- UI-10: Retire and Reactivate act at once, with no pop-up, though a retired link changes what visitors count. (inferred from the code: campaigns/frontend/app.js:1214-1218)
- UI-8: "Correct destination" is left off the landing-page link's row. (inferred from the code: campaigns/frontend/app.js:1211-1213)
- UI-8: In Correct destination the Name box is disabled. (inferred from the code: campaigns/frontend/app.js:1230)
- UI-7: A purpose sentence sits above the links. (inferred from the code: campaigns/frontend/index.html:816)
- UI-16: The Submissions cell joins form counts with commas. (inferred from the code: campaigns/frontend/app.js:1207)
- Pass in doubt, UI-10: Copy falls back to the browser's own prompt only when the shared pop-up is not loaded. With UI_POPUPS on it uses the shared pop-up. (inferred from the code: campaigns/frontend/app.js:1155-1169)

#### Recipients tab (lists only)

- UI-22: Previous and Next buttons, 50 a page, and a "1–50 of 400" range. (inferred from the code: campaigns/frontend/index.html:857-860, campaigns/frontend/app.js:1415-1422)
- UI-14: Recipients are shown by name or address as plain text; an email address is not a compose link. (inferred from the code: campaigns/frontend/app.js:1397)

#### Responses tab

- UI-14: The Email column shows the address as plain text. (inferred from the code: campaigns/frontend/app.js:1299)
- UI-27: The Link column shows the link's raw token, and Touches shows the vendor's piece id. Codes in screen text. (inferred from the code: campaigns/frontend/app.js:1299, campaigns/frontend/app.js:1322)
- ~~UI-10: Simulate delivered, returned and a STOP reply act at once. These are dry-run tools; see the question below. (inferred from the code: campaigns/frontend/app.js:1328-1347)~~ Struck: ruled by question 27 (Doug, 12-10-26, option A): controls shown only in dry run are outside the standard.

#### Analytics tab

- UI-29: A failed dashboard shows the raw error text in a hint line ("Request failed (500)"), with no Try again beside it. (inferred from the code: campaigns/frontend/app.js:1445, campaigns/frontend/app.js:1458)
- UI-27: "No dashboard has been set up for campaigns yet (Analytics must be on at /setup)." names a setting page in member text. (inferred from the code: campaigns/frontend/app.js:1446)
- UI-7: A purpose sentence sits above the panels. (inferred from the code: campaigns/frontend/index.html:832)

### Lists tab, list view (`/campaigns/#lists`)

- UI-4: The Preview pane is capped at 34rem wide, which also fights the divider's own maximum of 900 pixels. (inferred from the code: campaigns/frontend/listview.css:70, campaigns/frontend/listview.js:1233)
- UI-31: Type (All, Dynamic, Static), In Constant Contact and Retired are toggle chips. Filters are drop-down lists, one per filter. (inferred from the code: campaigns/frontend/index.html:142-150)
- UI-16: The Partners, Events and Funders columns join names with commas. (inferred from the code: campaigns/frontend/listview.js:137)
- UI-16: Preview's "Built to reach" and "Used by" join names with commas and " · ". (inferred from the code: campaigns/frontend/listview.js:252-253, campaigns/frontend/listview.js:301)
- UI-29: Preview's failed read writes "Could not read the list: " and the raw error, with no Try again. (inferred from the code: campaigns/frontend/listview.js:322)
- UI-10: Refresh in Preview starts a count at once and reports in the page's line. A count changes nothing, so this may pass; its report still fails UI-18. (inferred from the code: campaigns/frontend/listview.js:326-339)

#### New list pop-up

- UI-27: The kind choices are long strings joined by dashes ("Dynamic — a search: who to include…"). (inferred from the code: campaigns/frontend/listview.js:367-369)

### Lists tab, Edit list (`/campaigns/#lists?list={id}&edit=1`)

- UI-28: Editing a list is a full page with a save bar, not an Edit pop-up. (inferred from the code: campaigns/frontend/index.html:180-272)
- UI-30: The way back is "← Lists" as a link. The rule wants "← Back to Lists" returning to the exact place. (inferred from the code: campaigns/frontend/index.html:181)
- UI-9: The second button reads "More ▾". The rule names it Other Actions ▾. (inferred from the code: campaigns/frontend/index.html:189)
- UI-9: Refresh, View members ↗, More ▾ sit beside the heading with no single main action. (inferred from the code: campaigns/frontend/index.html:186-195)
- UI-11: A condition "after" or "before" a date is a raw browser date box. (inferred from the code: campaigns/frontend/listview.js:708)
- UI-22: The static list's members page with Previous and Next. (inferred from the code: campaigns/frontend/index.html:251, campaigns/frontend/listview.js:1274-1282)
- UI-23: The members' tick column and "Remove from this list" bar are the page's own; the header box ticks only this page. (inferred from the code: campaigns/frontend/index.html:239-246)
- ~~UI-8: "+ Associated with a partner or funder", "+ Attended an event" and the matching Leave out button are hidden on a CRM without partner associations. (inferred from the code: campaigns/frontend/index.html:220-228, campaigns/frontend/listview.js:1177)~~ Struck: ruled by question 2 (Doug, 12-10-26, option A): an action whose feature is switched off, or whose CRM field does not exist, is left out by design.
- UI-20: "+ Add people" is gold inside the members card. (inferred from the code: campaigns/frontend/index.html:237)
- UI-27: The file group says "One CRM id or email address per line" and "match by CRM id". Internal words. (inferred from the code: campaigns/frontend/listview.js:719, campaigns/frontend/listview.js:740)
- UI-20: The file group uses the browser's own Choose File control. (inferred from the code: campaigns/frontend/listview.js:722)
- UI-4: The file group's box is capped at 40rem. (inferred from the code: campaigns/frontend/listview.css:125)
- UI-7: A purpose sentence sits under "Who is on it" and under Name. (inferred from the code: campaigns/frontend/index.html:213, campaigns/frontend/index.html:202)

#### Add people drawer

- UI-18: Add people is a hand-built side drawer, not a pop-up. It has two ways out (Close at the top, Cancel at the foot) and Cancel sits left of Add people. (inferred from the code: campaigns/frontend/index.html:274-290)
- UI-31: "Look in" is a row of chips. (inferred from the code: campaigns/frontend/index.html:278)

### Lists tab, old screens (`CAMPAIGN_LIST_SCREENS` off)

- UI-10: The list's Name, Notes and builder are a form drawn above the members grid on the page. (inferred from the code: campaigns/frontend/index.html:319-357)
- UI-9: Save, Run now, Copy to a new static list, Retire and Delete sit in one row. (inferred from the code: campaigns/frontend/index.html:321-327)
- UI-11: Date conditions are raw date boxes. (inferred from the code: campaigns/frontend/lists.js:456)
- UI-22: The members grid pages with Previous and Next. (inferred from the code: campaigns/frontend/index.html:401-404)
- UI-5: The lists, find, used-by and members tables are not given the shared grid. (inferred from the code: campaigns/frontend/index.html:300, campaigns/frontend/index.html:383, campaigns/frontend/index.html:388)
- UI-7: An introduction paragraph sits above the tab, and a purpose line under Add people. (inferred from the code: campaigns/frontend/index.html:292, campaigns/frontend/index.html:364)

### List members (`/campaigns/lists/{id}/members`)

- UI-30: The page opens in a browser tab of its own, with "Edit list" opening the main page in yet another named tab. Same tab with ← Back to … is the rule; see the question below. (inferred from the code: campaigns/frontend/list-members.html:29, campaigns/frontend/listview.js:34)
- UI-22: The grid pages with Previous and Next and a "Rows" choice of 20 to 200. (inferred from the code: campaigns/frontend/list-members.html:65-71)
- UI-18: Warnings and successes go to a status line on the page (`lm__notice--warn`, `--ok`), which hides itself after 9 seconds. The bridge catches only the error class. (inferred from the code: campaigns/frontend/list-members.js:53-58)
- UI-18: The Leave out pop-up puts Cancel left of Leave out. (inferred from the code: campaigns/frontend/list-members.html:80-83)
- UI-14: The Email address column is plain text. (inferred from the code: campaigns/frontend/list-members.js:203)
- UI-5: Several columns cannot sort ("read one page at a time"). Once the grid loads its whole list (UI-22) they should. (inferred from the code: campaigns/frontend/list-members.js:33)
- UI-8: "Leave out…" appears only on a dynamic list that is not ready-made. A static list has no such action by design, so the dynamic-only part passes; the ready-made case is hidden. (inferred from the code: campaigns/frontend/list-members.js:169, campaigns/frontend/list-members.js:211)
- UI-6: The reach cells show ✓, — or ? with no words for "?", which means "not counted yet". (inferred from the code: campaigns/frontend/list-members.js:162-165)
- UI-25: A list has no designed View screen: this members page and Preview are the only read views. (inferred from the code: campaigns/frontend/listview.js:268-311)

### Calls tab (`/campaigns/#calls`)

- UI-10: In the classic layout, "Record the call" opens a form inside the grid under the row. (inferred from the code: campaigns/frontend/calls.js:101-166)
- UI-5: The side panel layout is the page's own two-column split, not the shared preview divider. (inferred from the code: campaigns/frontend/index.html:435-446, campaigns/frontend/styles.css:232)
- UI-5: The "Done today" table is not given the shared grid. (inferred from the code: campaigns/frontend/index.html:449-452)
- UI-18: The do-not-call warning and "There is no number on this record" are drawn with the error class inside the side panel, so the bridge raises a pop-up each time the panel is drawn again. (inferred from the code: campaigns/frontend/calls.js:252-253, campaigns/frontend/calls.js:117)
- UI-18: The call list's own warning and message lines (`cm__warning`, `cm__notice`) sit on the page and are not caught. (inferred from the code: campaigns/frontend/index.html:420-421, campaigns/frontend/calls.js:53-55)
- UI-18: A recorded call, a copied link and "Choose the day and time" go to the page's line. (inferred from the code: campaigns/frontend/calls.js:273-274, campaigns/frontend/calls.js:316, campaigns/frontend/calls.js:340)
- UI-20: Interested and Plan the call are gold among the content. (inferred from the code: campaigns/frontend/calls.js:304, campaigns/frontend/calls.js:311)
- UI-8: The "Call again" time picker is hidden until Call again is pressed. A section opened by a button is not a hidden button, so this probably passes. (inferred from the code: campaigns/frontend/calls.js:300)
- UI-34: Panel rows open on a click but cannot take the keyboard's focus. (inferred from the code: campaigns/frontend/calls.js:214)
- UI-14: The side panel's Email fact is plain text. (inferred from the code: campaigns/frontend/calls.js:260)
- UI-32: Phone numbers are shown as stored, not as `(216) 555-0123`. (inferred from the code: campaigns/frontend/calls.js:194)
- UI-16: Consequences of a recorded call are joined with commas in the message. (inferred from the code: campaigns/frontend/calls.js:337)
- UI-7: A purpose sentence sits above the call list. (inferred from the code: campaigns/frontend/index.html:419)

### Imports tab (`/campaigns/#imports`)

- UI-9: A template's name is a link that opens the editing pop-up, and "which were left?" is a link that opens a pop-up. Actions are buttons. (inferred from the code: campaigns/frontend/imports.js:71, campaigns/frontend/imports.js:123)
- UI-10: Undo this import confirms by changing the button to "Press again to undo" and writing a warning on the page. The rule wants a confirmation pop-up. (inferred from the code: campaigns/frontend/imports.js:154-160)
- UI-18: "Why it failed" asks with a "Close" action button beside the foot's Cancel. (inferred from the code: campaigns/frontend/imports.js:131)
- UI-7: A purpose paragraph sits under Templates. (inferred from the code: campaigns/frontend/index.html:651)
- UI-16: The old import grid's Result cell joins counts with commas. (inferred from the code: campaigns/frontend/app.js:2654)

#### Import leads pop-up and Preview pop-up

- UI-20: The spreadsheet is chosen with the browser's own Choose File control. (inferred from the code: campaigns/frontend/imports.js:319, campaigns/frontend/app.js:2673)
- UI-18: The Preview pop-up draws "Confirm and write N rows", and after the write "Show these leads" and "Close", inside its body while its foot keeps "Cancel". The buttons belong in the foot, Close rightmost. (inferred from the code: campaigns/frontend/imports.js:497-499, campaigns/frontend/imports.js:539-541)
- UI-27: The preview's progress names "the delivery worker" and "the setting Import plan poll seconds at /setup". (inferred from the code: campaigns/frontend/imports.js:439, campaigns/frontend/imports.js:455)
- UI-27: The old import pop-up lists raw column names (`business_name`, `mailing_zip`, `qualified_by`…) as one long sentence. (inferred from the code: campaigns/frontend/app.js:2675)
- UI-16: The recognised columns are shown as one comma-joined run. (inferred from the code: campaigns/frontend/imports.js:351)

### Postcard preview (`/campaigns/api/campaigns/{id}/touches/{touchId}/preview`, built in Python)

- UI-1: The page loads no `busy.js`. (inferred from the code: campaigns/router.py:783-792)
- UI-3: The page carries no `cbm-org` meta tag and its title does not name the chapter. (inferred from the code: campaigns/router.py:783)
- UI-27: The foot shows "Touch <id> · status … · piece …" and the vendor's name. Codes in screen text. (inferred from the code: campaigns/router.py:788, campaigns/router.py:791)

### Postcard landing page (`/p/{token}`, public)

- ~~UI-18: Problems and failures are written into a status line above the buttons. A public page follows UI-18 too; see the question below. (inferred from the code: campaigns/landing_frontend/landing.html:105, campaigns/landing_frontend/landing.js:46-52)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- UI-27: "Please check your connection" and "Please enter an email address" use the banned filler. (inferred from the code: campaigns/landing_frontend/landing.js:58, campaigns/landing_frontend/landing.js:130)
- ~~UI-4: The introduction paragraph is capped at 64 characters wide. Probably acceptable as a reading measure on a public page; noted. (inferred from the code: campaigns/landing_frontend/landing.css:11)~~ Struck: ruled by question 4 (Doug, 12-10-26, option A): a block of running text may be held to about 75 characters a line; never a field, grid or panel.
- UI-29: An unknown or switched-off card answers the framework's JSON 404 and a 503 "temporarily unavailable" with no page around them. A visitor sees raw text. (inferred from the code: campaigns/landing.py:180, campaigns/landing.py:187, campaigns/landing.py:189)
- Pass: the address boxes are wired to address-paste (UI-13), and the page does not load `textsize.js`, as a public page should (UI-2). (inferred from the code: campaigns/landing_frontend/landing.js:33)

## The Ambassador Program (`/ambassador/`)

### Ambassador Activity (`/ambassador/`)

- UI-8: "Review list" is hidden from a member who is not a reviewer. The rule wants it shown, with a pop-up naming the team it is for. (inferred from the code: ambassador/frontend/index.html:25, ambassador/frontend/app.js:77)
- UI-9: "Not this person" is an action drawn as underlined link text. (inferred from the code: ambassador/frontend/index.html:89, ambassador/frontend/styles.css:41-42)
- UI-18: A failure to read My activity is written into its help line ("Your activity could not be read: …"), which the bridge does not catch. (inferred from the code: ambassador/frontend/app.js:439)
- UI-29: That line shows the raw error text and offers no Try again. (inferred from the code: ambassador/frontend/app.js:439)
- ~~UI-18: "That's a member…" sits on the page as a `role="status"` note the bridge does not catch. It warns while the member types, so it may be acceptable as a field note; see the question below. (inferred from the code: ambassador/frontend/index.html:91)~~ Struck: ruled by question 29 (Doug, 12-10-26, option A): a note under its field while typing is a field note under UI-28.
- UI-27: A report still being recorded reads "Not recorded yet — the program team has been told", a dash aside. (inferred from the code: ambassador/frontend/app.js:460)
- UI-14: Suggested people show their email address as plain text. (inferred from the code: ambassador/frontend/app.js:322)
- UI-32: Dates are formatted by hand with `toLocaleDateString`. Choice 26 defers this. (inferred from the code: ambassador/frontend/app.js:417-421)
- UI-25: A report has no View screen; My activity's row offers only Correct. (inferred from the code: ambassador/frontend/app.js:444-471)
- UI-7: A purpose line sits under "My activity" when the help is written ("You can correct the date…"). It is a rule the member needs, so it may pass. (seen on screen; code: ambassador/frontend/app.js:432-433)
- Pass in doubt, UI-1: `busy.js` loads at the foot of the body, but it is still the first script on the page. (inferred from the code: ambassador/frontend/index.html:182)
- UI-30: The top-left button reads "← Back to My Mentor Profile", naming the last application visited rather than where the page was opened from. The same happened on My Mentor Profile ("← Back to Client Management"); see Shared pieces. (seen on screen)
- UI-35: At 700 pixels the form fits and the activity choices sit two to a row; passes. Not seen at full width beyond the code. (seen on screen)
- Not checked: the Correct your report pop-up, because Joe Mentor has no report to correct.

#### Correct your report pop-up

- UI-11: The Date field is a raw browser date box. (inferred from the code: ambassador/frontend/index.html:160)
- UI-18: The pop-up is hand-built with no Escape and no Enter handling, and is capped at 36rem wide. (inferred from the code: ambassador/frontend/index.html:155-176, ambassador/frontend/styles.css:70-71)
- UI-18: A report past its correction window opens the same pop-up with the fields and Save hidden and the message where the fields were, under a button still reading Cancel. A message pop-up says what happened and offers Close. (inferred from the code: ambassador/frontend/app.js:493-505)
- UI-8: That path hides the Save correction button by script. (inferred from the code: ambassador/frontend/app.js:497)
- UI-28: Cancel discards typed changes without asking "Discard your changes?", and there is no draft. (inferred from the code: ambassador/frontend/app.js:177)
- UI-20: Cancel is a pale navy second button, not the neutral grey of UI-18. (inferred from the code: ambassador/frontend/index.html:173)

### Ambassador Review (`/ambassador/review/`)

- UI-7: A purpose line sits under the page title. The shared header folds it (choice 13), so it is listed only in case it survives. (inferred from the code: ambassador/frontend/review/index.html:21)
- UI-6: The list and the detail are plain panels with no navy head band and no panel title. (inferred from the code: ambassador/frontend/review/index.html:37-61, ambassador/frontend/styles.css:13-17)
- UI-25: An item opens as a list of label and value pairs in a fixed order, the empty ones left out. A record needs a designed View screen. (inferred from the code: ambassador/frontend/review/review.js:115-139)
- UI-24: The values sit in tinted boxes under grey labels, the treatment UI-15 keeps for answers. Labels and values follow UI-24's shared style. (inferred from the code: ambassador/frontend/styles.css:79-81)
- UI-10: Mark follow-up done, Link to a record, Create as a new … referral, Dismiss and Mark as read all act at once from forms drawn on the page. Every action opens a pop-up, and creating a referral cannot be undone here. (inferred from the code: ambassador/frontend/review/review.js:152-219)
- UI-18: Failures and refusals ("Write what was done before marking it done.") go into `detailError`, which the bridge catches; but successes go into `detailOk`, a status line on the page, and the page reloads under it after 0.9 seconds. (inferred from the code: ambassador/frontend/review/review.js:157, ambassador/frontend/review/index.html:105)
- UI-29: A failure with no reason from the server shows "The server answered 500.". (inferred from the code: ambassador/frontend/review/review.js:32)
- UI-30: "Back to the list" sits at the foot of the detail. The rule wants "← Back to …" at the top left, returning to the same place. (inferred from the code: ambassador/frontend/review/index.html:106-108)
- UI-9: Three "Create as a new … referral" buttons, Dismiss and Mark as read sit side by side with no single main action. (inferred from the code: ambassador/frontend/review/index.html:86-101)
- UI-14: The detail's Email is plain text. (inferred from the code: ambassador/frontend/review/review.js:131)
- UI-32: Dates are formatted by hand with `toLocaleDateString`. (inferred from the code: ambassador/frontend/review/review.js:67-71)
- UI-7: Purpose sentences sit under "Place this contact" and "The ambassador corrected our records". (inferred from the code: ambassador/frontend/review/index.html:75, ambassador/frontend/review/index.html:100)
- UI-8: Typing in "Find the record by name" before choosing a kind writes a refusal line rather than a pop-up. The bridge catches it, so this passes once the bridge is on. (inferred from the code: ambassador/frontend/review/review.js:202-206)

## Training (`/courses/`)

### The page as a whole, every Training page

- UI-29: When a Training page cannot load, the whole page is replaced by one red line of the server's words, such as "The server answered 500.", and a link home. The member is offered no Try again and no reference to copy. The rule wants what happened, Try again, Home and a reference, and never technical detail. (inferred from the code: courses/frontend/assets/center.js:31, center.js:40, courses/frontend/assets/list.js:22, courses/frontend/assets/course.js:44, courses/frontend/assets/report.js:27, courses/frontend/assets/record.js:297)
- UI-32: Every course status, completion date and "Last activity" from the server is written as 12-09-26, which is a two-digit year with dashes. Examples are "Completed 1.0 on 12-09-26", the done banner and the report's Last activity column. The rule wants the member's date format, Dec 9, 2026 by default. Deferred by choice 26. (inferred from the code: courses/service.py:63, service.py:113, service.py:437, courses/router.py:104)
- UI-27: "Training courses are not switched on." and "The Training center is not switched on." talk about switches. The rule wants the member's words, such as "Training is not available on this system yet." (inferred from the code: courses/frontend/assets/list.js:84, center.js:300, report.js:254, record.js:398)

### Your courses (`/courses/`, the list shown when the Training center is off)

- UI-20: Every course card carries a gold Start, Continue or Open button. That makes it a main-action button repeated among the content. The rule wants compact, pale navy buttons among content. Deferred by choice 4. (inferred from the code: courses/frontend/assets/list.js:50)
- Pass, in doubt: the empty state "There are no courses for the applications you use yet." says what would be there. It offers no first action, but a member has none to take. (inferred from the code: courses/frontend/index.html:41)

### Training center (`/courses/`, with the Training center on)

- UI-20: Each course row has a gold Start, Continue or Open button among the content. The rule wants compact, pale navy row buttons. Deferred by choice 4. (seen on screen; code: courses/frontend/assets/center.js:226)
- UI-9: The row menu reads "Other actions ▾" with a lower-case a. The rule names it **Other Actions ▾**, and UI-27 wants one name per thing. System Settings and Server Administration already spell it with a capital. (inferred from the code: courses/frontend/assets/center.js:68)
- UI-18: If "Remind me again" fails, the failure is written into the yellow notice line at the top of the list, which has `role="status"` and the class `tc__notice`, so the bridge (choice 5) does not catch it. The same happens when the list cannot be read again after a restart. The rule wants a message pop-up. (inferred from the code: courses/frontend/assets/center.js:191, center.js:279, courses/frontend/center.html:54)
- UI-16: "Also for:" runs every other team a course is for into one comma-separated line. With three or more teams, the rule wants one per line. (inferred from the code: courses/frontend/assets/center.js:208)
- ~~UI-31: The search box narrows the course rows, but it has no Clear button, no highlight of the matched words, and matches the whole phrase rather than each word on its own. The rows are a list of panels, not a grid, so this is in doubt. (inferred from the code: courses/frontend/assets/center.js:182)~~ Struck: ruled by question 17 (Doug, 12-10-26, option C): the course rows are a short list, not a grid, so UI-31 does not apply.
- UI-30: The top-left button reads "← Back to My Email", the last application visited (Shared pieces 17a). (seen on screen)
- In doubt: the two test courses, *Mentor onboarding test* and *Training reminder test*, are listed for Joe Mentor; they are meant to be hidden outside the Association (`OPEN-ITEMS.md` #92), and this is the Association's training system, so it may be intended. (seen on screen)

### Training center: Restart pop-up and History pop-up

- UI-18: These are hand-built pop-ups. They have an × close in the top corner, and a click on the dimmed page behind closes them. The rule wants no × and no close on an outside click. Their look is deferred by choice 8, but this is the work phase 6 owes. (inferred from the code: courses/frontend/center.html:66, courses/frontend/assets/center.js:316)
- UI-18: Cancel or Close is styled as a pale navy action button, not the neutral grey of a way back. The rule wants grey for Cancel or Close. Deferred by choice 8. (inferred from the code: courses/frontend/assets/center.js:112)
- UI-18: The pop-up is at most 640 pixels wide, and the History pop-up can hold a long list. The rule wants about 90% of the window, except for a very compact message. The History list is not compact. Deferred by choice 8. (inferred from the code: courses/frontend/assets/styles.css:231)
- UI-18: The Restart button reads "Restart". The rule wants the button named by what it does, such as *Restart this course*. This is a minor point. (inferred from the code: courses/frontend/assets/center.js:126)
- UI-32: History writes each completion as "Completed 12-09-26 14:30", which is a two-digit year and a 24-hour clock. The rule wants the member's date format and a 12-hour time, such as Dec 9, 2026 2:30 PM. Deferred by choice 26. (inferred from the code: courses/frontend/assets/center.js:150)
- UI-34: Focus is not kept inside the pop-up. It is a plain `div` with `aria-modal`, not a modal `dialog`, so Tab can wander to the page behind. The rule wants the keyboard held inside the pop-up while it is open. (inferred from the code: courses/frontend/center.html:61)

### A course (`/courses/<course>`)

- UI-18: When a save is refused because the browser has signed in as someone else, the page writes the reason into the bar and puts a "Reload this page" button beside it. The bar is a `role="alert"` region, so the bridge moves its text into a message pop-up and hides the bar. The pop-up carries only the text and Close. The Reload button stays in the hidden bar, so the member is told to reload and offered no way to do it. The rule wants the pop-up to offer the next step. (inferred from the code: courses/frontend/assets/course.js:70, course.js:79, frontend/shared/dialog.js:270)
- UI-18 and UI-16: When Complete course is pressed early, the "Still to do" box lists the steps not ticked and the checkpoints not answered, each as a link to that step. The box has `role="alert"`, so the bridge shows its text in a pop-up and hides the box. The pop-up shows the text of every heading and list item run together with no spaces or line breaks, such as "Still to do:2 steps not ticked3.2 Open the record3.4 …". The links are gone. The rule wants one item per line and the way to each item. (inferred from the code: courses/frontend/assets/course.js:507, courses/frontend/course.html:49, frontend/shared/dialog.js:260)
- UI-18: A checkpoint answer that was not saved says "Not saved: " and the server's words, in small grey text under the box. That line is a live region with no alert role and no error class, so the bridge does not catch it, and a member will not notice it. The rule wants a message pop-up. (inferred from the code: courses/frontend/assets/course.js:450)
- UI-18: The mentor onboarding outcome is written onto the page above the course. When it fails ("Training completed could not be ticked on your mentor profile"), it is a status line with `role="status"`, so the bridge does not catch it. The rule wants a failure in a pop-up. (inferred from the code: courses/frontend/assets/course.js:489, courses/frontend/course.html:44)
- UI-8: Save — next step under an empty checkpoint does nothing but put the cursor in the box. No message says what is missing. The rule wants a pop-up such as "Type your answer first." (inferred from the code: courses/frontend/assets/course.js:187)
- UI-26: I need help is moved from the step's title row to the foot of the step, beside Done — next step, at 40 pixels high. The rule wants I need help as a compact button in the step's title row. (inferred from the code: courses/frontend/assets/course.js:175, courses/frontend/assets/styles.css:420)
- UI-20: Every step has a large gold-brown "Done — next step" button, 44 pixels high, among the content, and every checkpoint has a "Save — next step" button in the same style. The rule wants compact, pale navy buttons among content. The gold is for the page's one main action. (inferred from the code: courses/frontend/assets/styles.css:414, course.js:166, course.js:185)
- UI-27: "Done — next step" and "Save — next step" set an aside off with a dash, which the rule bans. Better: *Done, next step*, or *Done* alone. (inferred from the code: courses/frontend/assets/course.js:166, course.js:185)
- UI-29: When help cannot answer, the help panel shows "Help could not answer: " followed by the server's raw words, which can be "The server answered 502.". The rule wants plain words and no technical detail. (inferred from the code: courses/frontend/assets/course.js:384)
- UI-27: "Help is unavailable on this system just now." and "Training completed could not be ticked … just now" use the filler word "just". (inferred from the code: courses/helpagent.py:86, courses/onboarding.py:74)
- ~~UI-21: Where a course names a training sign-in, the step shows the training password on screen with its own Copy button. The rule says a secret such as a password is never shown in the first place. See Questions for Doug. (inferred from the code: courses/render.py:383)~~ Struck: ruled by question 30 (Doug, 12-10-26, option A): a secret may be shown once where the member must copy it, with its own Copy button, never by double-click and never again.
- UI-34: The section list's buttons and the course's step titles can be opened by mouse to look ahead, but a later step's title is a `label` holding the tick box. By keyboard, Space ticks the step rather than opening it to look. The rule wants every action usable without a mouse. (inferred from the code: courses/frontend/assets/course.js:155)
- Pass, in doubt: the I need help panel is a side panel used beside the step, not a pop-up. UI-18's exception for a pop-up used alongside the page covers it, so its Close is not required to be grey and rightmost. (inferred from the code: courses/frontend/course.html:52)

### My training record (`/courses/record`)

- UI-32: Each completion is written as 12-09-26 14:30, which is a two-digit year and a 24-hour clock. The printed line reads "printed 12-09-26". The rule wants the member's date format and a 12-hour time. Deferred by choice 26. (inferred from the code: courses/frontend/assets/record.js:319, record.js:326)
- UI-18: A failed Download CSV says "The file could not be made: " and the server's words in the small status line beside the buttons. The line has `role="status"`, so the bridge does not catch it. The rule wants a message pop-up. (inferred from the code: courses/frontend/assets/record.js:379, courses/frontend/record.html:46)
- UI-8: Print and Download CSV pressed before the record is read say so in the same status line, not in a pop-up. (inferred from the code: courses/frontend/assets/record.js:363, record.js:407)

### Training report (`/courses/report`)

- UI-9: The counts line ("12 people · 4 completed · 3 in progress …") is a row of filter buttons drawn as blue underlined text, which looks like links. The rule wants an action to look like a button. Better still, UI-5 and UI-31 want filters as a drop-down list in the toolbar, with a chip under it. (inferred from the code: courses/frontend/assets/report.js:52, courses/frontend/assets/styles.css:117)
- UI-18: A course whose people cannot be read, and a failed Download, are written into the small status line beside the picker. That line has `role="status"`, so the bridge does not catch it. The grid is left blank. The rule wants a pop-up, and UI-29 wants "This panel could not load." with Try again in place of the blank grid. (inferred from the code: courses/frontend/assets/report.js:202, report.js:226, courses/frontend/report.html:46)
- UI-29: When the answers pane or the help questions cannot be read, they show a red line with the server's raw words, such as "The answers could not be read: The server answered 500." There is no Try again. (inferred from the code: courses/frontend/assets/report.js:144, report.js:181)
- UI-7: "Help questions, by step" is followed by a one-line sentence saying what the section holds. The rule wants the title, then the content. (inferred from the code: courses/frontend/report.html:73)
- UI-27: That sentence reads "What trainees asked I need help, and what it answered". It needs **I need help** named as a button, for example "What trainees asked through **I need help**, and the answers." (inferred from the code: courses/frontend/report.html:73)
- UI-16: The Teams column joins every team with commas. A member of three or more teams gets a run-on list. In a grid cell this is in doubt. (inferred from the code: courses/frontend/assets/report.js:79)
- UI-27: "This deployment offers no courses yet." uses the internal word "deployment". The rule wants the member's words, such as "There are no courses on this system yet." (inferred from the code: courses/frontend/assets/report.js:243)
- UI-6: The section "Help questions, by step" and the answers pane are drawn without the shared panel: a plain heading and a bordered box, with no navy head band. The rule wants the panel standard on a reworked screen. The page is not yet converted, so this is phase 6's work. (inferred from the code: courses/frontend/report.html:63, report.html:71)
- UI-34: The answers' question label is 0.8 rem (about 13 pixels), and a person's note is 0.8 rem. Both sit at or just under the 13-pixel floor. (inferred from the code: courses/frontend/assets/styles.css:126, styles.css:137)

### The standalone runbook page (`courses/render.py`, made by `scripts/build_runbook.py`)

- UI-4: The runbook page's body is capped at 60 rem wide (`.wrap { max-width: 60rem }`). UI-26 says the course page and the runbook pages share one renderer. If the runbook page counts as a page this repository serves, the rule wants no width cap. It is a published page made by a script, so this is in doubt. (inferred from the code: courses/render.py:472)

## System Settings (`/setup/`)

### The page as a whole

- UI-18 and UI-10: The confirm-or-revert banner ("1 change will undo itself unless you confirm the system still works") is a `role="alert"` region that redraws every second to count down. The bridge (choice 5) takes its text into a message pop-up and hides the banner. Each second the text changes, so the bridge opens another pop-up on top of the last one. The "It works — keep it" button stays inside the hidden banner, so the administrator cannot confirm the change, and it undoes itself. This is the most serious failure in the group. The rule wants one pop-up, with the countdown and **Keep this change** as its main button. (inferred from the code: setup/frontend/app.js:365, app.js:387, app.js:390, setup/frontend/index.html:52, frontend/shared/dialog.js:263)
- UI-18: After a save, three messages are written into a blue banner at the top of the page instead of a pop-up. They are "… was undone. It saved, but the system stopped working with it", "… is saved, but could not be checked" and the restart notice. The banner has `role="status"`, so the bridge does not catch it. The first two are warnings that need a pop-up. The rule wants a message pop-up. (inferred from the code: setup/frontend/app.js:535, app.js:544, app.js:555, setup/frontend/index.html:46)
- UI-18: The mailing service's result on return from its sign-in ("The mailing service could not be connected: …") is written into the same blue banner, not a pop-up. (inferred from the code: setup/frontend/app.js:1244)
- UI-18 and UI-29: When "It works — keep it" fails, the failure goes only to the browser's console. The administrator sees nothing, and the change will still undo itself. The rule wants a pop-up saying what happened and what to do. (inferred from the code: setup/frontend/app.js:399)
- UI-29: When the page cannot load, it is replaced by the server's words, which can be "HTTP 500", and a link "Return to the sign-in page". The rule wants what happened, Try again, Home and a reference. (inferred from the code: setup/frontend/app.js:36, app.js:45, setup/frontend/index.html:28)
- UI-27, restated by question 22 (Doug, 12-10-26, option C: each setting's key may stay on System Settings, so the key line itself passes; the other internal words below still fail): The page shows internal names throughout. Every setting row shows its key in monospace under its label, such as `SETTINGS_OVERRIDES`. The break-glass banner names `SETTINGS_OVERRIDES=false` and "the deployment overlay". The overdue and restart lists name keys as code. Process names ("web", "worker") appear as chips. The rule bans setting and switch names in screen text. See Questions for Doug: this page's readers are administrators who need the key. (seen on screen; code: setup/frontend/app.js:125, app.js:79, app.js:155, app.js:418, setup/frontend/index.html:37)
- UI-16: The overdue banner, the "waiting for a restart" note and a scoped override's chip join their items with commas. With three or more, the rule wants one per line. (inferred from the code: setup/frontend/app.js:81, app.js:155, app.js:244, app.js:418)
- UI-34: Chips and setting keys are 0.72 rem and 0.75 rem (about 11.5 and 12 pixels). The rule wants nothing under 13 pixels. (inferred from the code: setup/frontend/styles.css:77, styles.css:81)
- UI-27: Screen text sets many asides off with dashes, which the rule bans. Examples: "Doing nothing is safe — it reverts", "It works — keep it", "Temporary — remind me to review it" and "Running X now — will become Y". (inferred from the code: setup/frontend/app.js:375, app.js:383, app.js:112, setup/frontend/index.html:173)
- ~~UI-4: Every explanatory note (`.su__note`) is capped at 68 characters wide. The rule says no page, form or panel has a maximum width. A paragraph's measure is in doubt. (inferred from the code: setup/frontend/styles.css:151)~~ Struck: ruled by question 4 (Doug, 12-10-26, option A): a block of running text may be held to about 75 characters a line; never a field, grid or panel.

### Settings tab

- UI-9: Each setting's name is a borderless green button with an underline on hover, so it reads as a link, and it opens the edit pop-up. The rule wants an action to look like a button, such as a compact *Change* button in the row. The green also breaks UI-6, where green means healthy. (seen on screen; code: setup/frontend/app.js:124, setup/frontend/styles.css:72)
- UI-8: A read-only setting has no button at all, only grey text, so a click does nothing and says nothing. The rule wants the button there, and a pop-up on click saying why it cannot be changed. (inferred from the code: setup/frontend/app.js:122)
- UI-7: "Show all settings (read-only)" opens on a sentence about what the list is ("These are not curated for editing …"). The Restart required group opens on a long note of the same kind. The rule wants the title, then the content. (inferred from the code: setup/frontend/index.html:81, setup/frontend/app.js:136)
- UI-29: A filter that finds nothing says "Nothing matches that search." It does not name the search and offers no Clear search, and the "Only overridden" tick is not named either. (inferred from the code: setup/frontend/app.js:286, app.js:322)
- UI-27: The page's word "overridden" ("Only overridden", "3 overrides") is internal. A member's word would be "changed here". (inferred from the code: setup/frontend/index.html:69, setup/frontend/app.js:331)

### Change setting pop-up (opened from a setting's name)

- UI-18: The buttons read Cancel, Reset to deployment value, Save, with Cancel leftmost. The rule wants Cancel rightmost, in grey, with the actions to its left. Deferred by choice 8, but this is phase 6's work. (seen on screen; code: setup/frontend/index.html:186)
- UI-18: The whole pop-up scrolls as one, so on a short window the title and the buttons scroll away. The rule wants the title fixed at the top and the buttons fixed at the foot, with only the middle scrolling. (inferred from the code: setup/frontend/styles.css:126)
- UI-18: Escape does not close this pop-up. The page's Escape handler closes only a menu or the setup dialog. Enter does not save either. The rule wants Escape to do what Cancel does and Enter to save from a one-line field. (inferred from the code: setup/frontend/app.js:1647)
- UI-18: The pop-up is at most 46 rem wide. The rule wants about 90% of the window for a form. Deferred by choice 8. (inferred from the code: setup/frontend/styles.css:127)
- UI-34: Opening the pop-up does not move the keyboard into it, and closing it does not return the keyboard to the setting's button. (inferred from the code: setup/frontend/app.js:451, app.js:492)
- UI-11: "Temporary — remind me to review it" uses the browser's own date box (`<input type="date">`). The rule wants the shared date control. (seen on screen; code: setup/frontend/index.html:174)
- UI-8: That date box is disabled until Temporary is ticked. The two scope boxes are disabled for a setting that cannot be scoped, and the whole field is greyed to 55%. The rule wants every control active, with a message on use if it does not apply. Here the hint already says why, so the scope boxes could simply stay active and be refused on Save. (inferred from the code: setup/frontend/app.js:475, app.js:484, setup/frontend/styles.css:139)
- UI-8: "Reset to deployment value" is hidden when the setting is not changed here. The rule wants it visible, saying on click that there is nothing to reset. (inferred from the code: setup/frontend/app.js:491)
- UI-28 and UI-34: The second scope box ("Usernames, comma separated") has no label, only a hint inside the box. The rule wants a label above every field, and a hint never in place of one. (seen on screen; code: setup/frontend/index.html:180)
- UI-28: Teams and usernames are typed as one comma-separated line of text. The rule wants a long list of choices as a box that narrows the list as you type. (seen on screen; code: setup/frontend/index.html:179)
- UI-27, restated by question 22 (Doug, 12-10-26, option C: each setting's key may stay on System Settings, so the key line itself passes; the other internal words below still fail): The pop-up shows the setting's key in monospace under its title. The note says "The deployment overlay says …". Both are internal words. (inferred from the code: setup/frontend/index.html:157, setup/frontend/app.js:470)
- UI-28: Cancel closes the pop-up with whatever was typed and never asks "Discard your changes?". (inferred from the code: setup/frontend/app.js:1654)
- UI-18: The page behind the pop-up is not dimmed. (seen on screen)
- UI-27: The note reads "The deployment value is "false".", the raw stored word. (seen on screen)

### Integrations tab (`/setup/#integrations/<service>`)

- UI-9: Each Other Actions ▾ item carries a grey description line under its name, such as "Run every check again now. Nothing is changed." The rule says items in a drop-down list carry no description, and the pop-up says what it does. (inferred from the code: setup/frontend/app.js:745)
- UI-27: The status line under each service names feature switches and missing credentials in its own words, joined by commas. Examples are "on (FLAG_A, FLAG_B)" and "credentials missing: …". Switch names are internal, and UI-16 wants one per line for three or more. Whether these are labels or keys could not be checked from the frontend. (inferred from the code: setup/frontend/app.js:623, app.js:626)
- UI-32: "last test passed 12-09-26 14:30" is written as a two-digit year with a 24-hour clock. The rule wants the member's date format. Deferred by choice 26. (inferred from the code: setup/frontend/app.js:682)
- UI-27: The runbook line names repository files in code ("Runbooks in the repository: `GDRIVE-DOCS-SETUP.md`, …"), joined with commas. Repository file names are internal. (inferred from the code: setup/frontend/app.js:1010)
- UI-27: Integration checks write "just now" ("Zoom could not issue a token just now", "Anthropic could not answer … just now") and add the raw exception to the line. (inferred from the code: integrations/checks/zoom.py:125, integrations/checks/zoom_meetings.py:136, integrations/checks/anthropic_api.py:56)
- Not checked on screen: the Integrations tab is switched off on the local copy.

### Setup, Fix and Review dialog (the setup wizard)

- UI-18: Close sits in the dialog's head, at the top right, not at the foot. In the finished state a second, gold Close appears at the foot. The rule wants one grey Close as the rightmost button at the foot. (inferred from the code: setup/frontend/index.html:145, setup/frontend/app.js:819)
- UI-18: A click on the dimmed page outside the dialog closes it. The rule says a click outside never closes a pop-up. (inferred from the code: setup/frontend/app.js:1611)
- UI-20: The dialog's second buttons (← Back, Ask Claude about this, Done, View) are white with a navy outline on a white dialog. The rule says a button is never only an outline in its background's colour. It wants the pale navy fill. (inferred from the code: setup/frontend/styles.css:242)
- UI-18: The dialog is at most 48 rem wide. The rule wants about 90% of the window. Deferred by choice 8. (inferred from the code: setup/frontend/styles.css:247)
- UI-18: A question step offers each answer as its own gold button. The rule wants one main action and the rest as second buttons. Deferred by choice 4. (inferred from the code: setup/frontend/app.js:877)
- UI-34: The dialog is a `div` with `aria-modal`, not a modal `dialog`, so Tab can reach the page behind. Closing does not return the keyboard to the button that opened it. (inferred from the code: setup/frontend/index.html:142, setup/frontend/app.js:789)
- Pass, in doubt: UI-17 is kept here. Each step shows what, why and how, is checked before the next, and opens at the first failing step, with Back. (inferred from the code: setup/frontend/app.js:810)

### Feature readiness tab

- UI-3: A feature's note names an organisation: "Cleveland's website frames three forms." The rule bans a hard-coded organisation name in page text. (seen on screen; code: setup/readiness.py:58)
- UI-27: A note names a repository file ("come from crm-plans/chapter-website.json"). The top line reads "CRM: <address> (dry-run) · worker heartbeat: 42s ago". Each feature shows its raw status ("blocked", "ready", "off", "unknown") and process ("web", "worker") as chips. "APP_BASE_URL is not set" names a setting. All are internal words. (inferred from the code: setup/readiness.py:51, setup/frontend/app.js:1057, app.js:1087, app.js:1137)
- UI-10: A fix button asks for confirmation by a second click within 15 seconds, with the question written in small text beside the button. Disconnect does the same within five seconds. The rule wants a confirmation pop-up naming what will change, with the action and Cancel. (inferred from the code: setup/frontend/app.js:1172, app.js:1197)
- UI-18: A fix's result and failure, Disconnect's result and failure, and Connect's refusal ("Connect is not possible yet.") are written as small grey text beside the buttons. The bridge does not catch them. The rule wants a pop-up for every failure. (inferred from the code: setup/frontend/app.js:1182, app.js:1209, app.js:1212, app.js:1226)
- UI-29: When the tab cannot load, it shows only the server's words in red, with no Try again. (inferred from the code: setup/frontend/app.js:1423)
- UI-32: The mailing connection's dates are cut from the server's stamp, such as "on 2026-12-09" and "token refreshed 2026-12-09 14:30", in UTC. The rule wants the member's date format and local time. (inferred from the code: setup/frontend/app.js:1116, app.js:1117, app.js:1120)

### Environment diff tab

- Pass, in doubt: Compare with the other environment fills a read-only grid, and an empty result says so in words ("The two environments agree on every curated setting."). It is not an action that changes anything, so it needs no pop-up. (inferred from the code: setup/frontend/app.js:1253)

### Operations tab

- UI-10: "Apply the plan" runs a job that changes data with one press. No pop-up confirms what will be changed. The rule wants every action to open a pop-up. (seen on screen; code: setup/frontend/app.js:1307, app.js:1375)
- ~~UI-8: A job that cannot run on this deployment shows its reason in place of its buttons, so Dry run and Apply are hidden. The rule wants the buttons there, with the reason in a pop-up on click. (inferred from the code: setup/frontend/app.js:1308)~~ Struck: ruled by question 2 (Doug, 12-10-26, option A): an action whose feature is switched off, or whose CRM field does not exist, is left out by design.
- UI-9: Each past run's "Show" is a borderless button styled as a link. The rule wants it to look like a button. (inferred from the code: setup/frontend/app.js:1345)
- UI-7: The tab opens on a paragraph about how jobs run ("A job that changes anything runs in two steps …"). The rule wants no purpose sentence before the content. (seen on screen; code: setup/frontend/index.html:116)
- UI-28 and UI-34: The reason box has no label, only "Reason (required to apply)" inside the box. The rule wants a label above, with "Required" after it. (seen on screen; code: setup/frontend/app.js:1317)
- UI-27 and UI-32: Run history shows raw words ("done", "refused", "dry-run") and the start time cut from the server's stamp ("2026-12-09 14:30"), in UTC. (inferred from the code: setup/frontend/app.js:1340, app.js:1342)
- UI-20: Every job card carries its own gold **Apply the plan**, so the tab shows a column of gold buttons. (seen on screen)

### History tab

- UI-29: If the history cannot be read, nothing at all is shown. The failure is caught and dropped, which leaves an empty grid. The rule wants "This panel could not load." with Try again. (inferred from the code: setup/frontend/app.js:1429, app.js:1665)
- UI-22: The history reads the newest 200 changes and stops, without saying so. The count does not name the whole list. The rule wants the whole list, loaded in batches of 200. (inferred from the code: setup/frontend/app.js:1398)
- UI-31: The grid's search is a separate "Filter by setting key" box with a Load button, matching keys only. The rule wants one search box per grid, narrowing as the member types, across every column. (inferred from the code: setup/frontend/index.html:129)
- UI-32: Each change's time is cut from the server's stamp ("2026-12-09 14:30"), in UTC. The rule wants the member's format and local time. (inferred from the code: setup/frontend/app.js:1404)
- UI-27: The Setting column shows the setting's key, not its label. (inferred from the code: setup/frontend/app.js:1405)
- UI-22: With nothing recorded, the grid says "Nothing recorded yet." and its count reads "1 row", counting the message as a row. (seen on screen)

### Website images (on the Settings tab, Website group)

- UI-7: The images section opens on a sentence about where each image appears. In doubt, because it tells the administrator what each image is for. (inferred from the code: setup/frontend/app.js:1480)
- Pass, in doubt: failures are written with the class `form-error`, which the bridge carries to a pop-up. The success "Uploaded. …" stays on the page, which choice 7 defers. (inferred from the code: setup/frontend/app.js:1462)

## User Administration (`/users/`)
- UI-30: The pages carry two Backs: **← Back to System Settings** (or **← Back to User Administration**) in the header, the last page visited (Shared pieces 17a), and a second small **Back to the list** above the title. (seen on screen)
- UI-28 and UI-35: The list's Type column is so narrow that "Administrator" breaks as "Administrato / r". (seen on screen)
- UI-8: The Permissions tab shows **Stop comparing** before any account is being compared. (seen on screen)
- UI-32: Account health shows "made 2026-11-12", the raw date, in its Why column. (seen on screen)
- Logins and their Contacts: switched off on the local copy, so only the "Message" pop-up and a blank page with "Return to User Administration" were seen (Shared pieces 4). (seen on screen)
- Not checked: Edit, New account and every Other actions item, because each changes an account.

### The page as a whole, every User Administration page

- UI-29: Every failure shows the server's raw words, such as "Request failed (500)". Several server messages append the CRM's own error text (`{message}: {exc}`). The rule wants plain words and a reference, never technical detail. (inferred from the code: users/frontend/app.js:29, users/router.py:66)
- UI-27: "User Administration is not switched on for this deployment." and "Linking logins to their Contacts is not switched on for this deployment." talk about switches and deployments. (seen on screen; code: users/frontend/app.js:44, users/frontend/contact-links.js:108)
- UI-32: Every date and time is formatted by hand with the browser's `toLocaleString`, as in "12/9/2026, 2:30:00 PM", with seconds. The rule wants the shared formatter and the member's date format. Deferred by choice 26. (seen on screen; code: users/frontend/app.js:52, users/frontend/health.js:41, health.js:80)
- UI-34: Focus rings are removed on the list's rows and the menus' items (`outline: none`), replaced by a pale background. The rule says the navy focus ring is never removed. (inferred from the code: users/frontend/styles.css:19, styles.css:74)
- UI-34: The chips are 0.75 rem (12 pixels). (inferred from the code: users/frontend/styles.css:25)

### The list of accounts (`/users/`)

- UI-22: The grid pages, with Previous and Next buttons and "Page 1 of 3" under it. The rule wants one continuous list with no page buttons, loaded whole in batches of 200. (seen on screen; code: users/frontend/index.html:58, users/frontend/app.js:438)
- UI-18: "This is the first page." and "This is the last page." are written into the count line above the grid, which has `role="status"`, so the bridge does not catch them. (inferred from the code: users/frontend/app.js:439, app.js:443)
- UI-29: A search or filter that finds nothing shows "No user account matches." It does not name the search and offers no Clear search or Clear filters. (inferred from the code: users/frontend/app.js:97)
- UI-16 and UI-14: List cells, such as an account's teams, are joined with commas. An email column, if the CRM's list shows one, is plain text, not a compose link. The columns come from the server, so whether an email column appears could not be checked. (seen on screen; code: users/frontend/app.js:57, app.js:88)
- UI-9: The toolbar's menu reads "Other actions ▾" with a lower-case a. The rule names it **Other Actions ▾**. (seen on screen; code: users/frontend/index.html:45, index.html:78)
- UI-10: New account opens a form in place of the list on the page, not a pop-up. The rule wants every action to open a pop-up. (inferred from the code: users/frontend/app.js:461)

### A CRM user account (`/users/?user=<id>`)

- UI-25: The account has no designed View screen. Its Details tab draws the CRM's own sections and fields in the CRM's order. Empty fields read "—", and nothing is marked *Always shown* or *Shown when filled*. The rule wants a View screen designed for reading, with a header naming the account, its status chip and its key facts. This is listed once for the record type. (seen on screen; code: users/frontend/app.js:164)
- UI-24: On every tab, each label sits to the left of its value, and the value is in a tinted box. An empty value reads "—". The rule wants the label above in small grey text, the value below in semibold dark text, and "Not set" in pale italics. (seen on screen; code: users/frontend/styles.css:34, styles.css:37, users/frontend/app.js:56)
- UI-14: Email addresses on the Details tab are plain text. The rule wants each to open the composer. (inferred from the code: users/frontend/app.js:127)
- UI-16: A list field, such as Roles, joins its names with commas. The rule wants one per line for three or more. (inferred from the code: users/frontend/app.js:142)
- UI-36: The open tab is not part of the page's address, so a reload or Back always lands on Details. The rule wants the open tab in the address. (inferred from the code: users/frontend/app.js:393)
- UI-18: A saved edit is announced in a green line on the page, "Saved: firstName, lastName.", or "Saved; nothing had changed.". Choice 7 defers success lines. The list of changed fields is a run of names, which UI-16 forbids for three or more. (inferred from the code: users/frontend/app.js:473)
- UI-27: The foot of the page reads "This page does not offer the CRM's Log in as another user (ruling U4)." A ruling number is an internal word. (seen on screen; code: users/frontend/index.html:104)

### Permissions tab

- UI-18 and UI-29: If the access cannot be read, the server's words replace the tab's content as plain text, with no Try again. The bridge does not catch it, and the same happens to the comparison search. (inferred from the code: users/frontend/app.js:270, app.js:287, app.js:293)
- UI-16: "No access" lists every record type the account cannot reach in one comma-separated line, which is often long. "Granted by" joins roles with semicolons. The rule wants one per line. (inferred from the code: users/frontend/app.js:253, app.js:242)
- UI-8: Stop comparing with nothing compared writes "No second account is being compared." into the list area on the page, not a pop-up. (inferred from the code: users/frontend/app.js:486)

### The person tab

- UI-3: A mentor profile's line reads "CBM email …", which names the organisation in screen text. The server's notes say the same ("… is the CBM email of the mentor profile …"). The rule wants `{{abbr}}`, or a neutral word such as "chapter email". (inferred from the code: users/frontend/app.js:329, users/service.py:502, users/service.py:737, users/contact_link.py:69)
- UI-27: "Drive folders: Not shown yet: Drive access is not recorded per person (plan § 6.1)." names a plan section. "The daily login check is not switched on here." talks about a switch. (inferred from the code: users/frontend/app.js:348, app.js:337)
- UI-18 and UI-29: If the person cannot be read, the server's words replace the tab's content, with no Try again. (inferred from the code: users/frontend/app.js:362)

### Preferences tab

- UI-28: Preferences are edited in place on the tab and saved with a button at its foot, not in an Edit pop-up. Nothing asks before leaving with unsaved changes, and no draft is kept. (inferred from the code: users/frontend/actions.js:386)
- UI-16: "Changed only in the CRM's own Preferences screen: …" lists every such field in one comma-separated line. "Saved: …" does the same. (inferred from the code: users/frontend/actions.js:407, actions.js:424)
- Pass, in doubt: the signature uses the shared rich text editor with the Insert logo button and no image upload, as UI-12 rules. (inferred from the code: users/frontend/actions.js:358)

### Edit and New account (`/users/?user=<id>`, Edit; `/users/`, New account)

- UI-28 and UI-10: The form replaces the page rather than opening as a pop-up. The rule wants Edit as a pop-up whose title and buttons stay fixed while its fields scroll. (inferred from the code: users/frontend/index.html:107, users/frontend/edit.js:423)
- UI-28: Cancel throws away whatever was typed without asking "Discard your changes?", and no draft is kept. (inferred from the code: users/frontend/edit.js:445)
- UI-28: Last name is marked by the hint "Needed." under the field. The rule wants "Required" after the label in small text. (inferred from the code: users/frontend/edit.js:264)
- UI-28: Fields are checked only on Save, one problem at a time, in a line under the form. They are not checked as each field is left or shown under the field. Phone numbers are not tidied. (inferred from the code: users/frontend/edit.js:373, edit.js:83)
- UI-18: When the server refuses a user name that belongs to a mentor profile, the page builds an error line with a link, "Open X in Mentor Administration" (ruling U3). The line has the class `form-error`, so the bridge shows its text in a pop-up and hides the line. The link is lost in the pop-up. The rule wants the pop-up to carry the way forward. (inferred from the code: users/frontend/edit.js:382, frontend/shared/dialog.js:270)
- UI-27: The API section's hint says "A new key is made on the Account actions tab with Generate a new API key". No tab of that name exists: the action is under **Other Actions ▾**. The rule wants things named exactly as the screen shows them. (inferred from the code: users/frontend/edit.js:304)
- UI-27: The section titles "Teams and Access Control" and "Misc" are the CRM's words. A member's words would be "Teams and roles" and "Other settings". (seen on screen; code: users/frontend/edit.js:282, edit.js:306)
- UI-18: A failed search under "Copy teams and roles from another account" writes the server's words into the list area on the page. (inferred from the code: users/frontend/edit.js:211, edit.js:216)

### Other Actions ▾ pop-ups on an account (Email a password-change link, Email a new password, Reset two-factor authentication, Generate a new API key, Deactivate, Activate, Delete)

- UI-18: Cancel is styled as a pale navy second button, not grey. After an action, the only button is a gold Close. The rule wants Cancel or Close grey and rightmost. Deferred by choice 8. (inferred from the code: users/frontend/actions.js:114, actions.js:88)
- UI-18: Delete's main button, "Delete it for good", is gold. Choice 10 makes a danger action red, and Enter must never run it. (inferred from the code: users/frontend/actions.js:268)
- UI-18: The pop-up is at most 44 rem wide and scrolls as one, so its title and buttons can scroll away. The rule wants about 90% of the window, with a fixed title and fixed buttons. Deferred by choice 8. (inferred from the code: users/frontend/styles.css:75)
- ~~UI-21: Generate a new API key shows the key and the HMAC secret on screen with Copy buttons. UI-21 says a secret is never shown. The key must be shown once to be used, so see Questions for Doug. (inferred from the code: users/frontend/actions.js:195)~~ Struck: ruled by question 30 (Doug, 12-10-26, option A): a secret may be shown once where the member must copy it, with its own Copy button, never by double-click and never again.
- Pass, in doubt: every action opens a pop-up that says what it does. Each button is named by its action ("Email the link", "Switch it off", "Make a new key"). A refusal is shown in the pop-up's foot. (inferred from the code: users/frontend/actions.js:98)

### Account health (`/users/health.html`)

- UI-29: If Check again fails, the whole page is replaced by the error and a link back, and every section is lost. The rule wants the failure in a pop-up, with the page left as it was. (inferred from the code: users/frontend/health.js:84, health.js:147)
- UI-32: The count line ends with the check's time from `toLocaleString`, and Last sign-in uses the same. Deferred by choice 26. (inferred from the code: users/frontend/health.js:80, health.js:41)
- UI-6: Each problem is a plain heading with a count in brackets, such as "Inactive with a team (3)". The rule wants a panel with the navy head band and the count as a pill. Phase 6 work. (seen on screen; code: users/frontend/health.js:101)
- Pass, in doubt: the line under each heading names that problem's fix. It is content, not a purpose line, so it is not listed under UI-7. An empty section says "None." In doubt against UI-29, which wants the empty line to say what would be there. (inferred from the code: users/frontend/health.js:102, health.js:103)

### Logins and their Contacts (`/users/contact-links.html`)

- UI-10: "Run the check now" links logins and, with copying on, overwrites logins' names and phones with one press. No pop-up says what will change. The rule wants every action to open a pop-up naming what it will do. (inferred from the code: users/frontend/contact-links.html:43, users/frontend/contact-links.js:179)
- UI-18: The check's result, including "The CRM refused 3: …" with each refused login, is written into a green line on the page with `role="status"`. The bridge does not catch it. A partial failure needs a pop-up. UI-16 wants the refused logins one per line, not joined with semicolons. (inferred from the code: users/frontend/contact-links.js:186, contact-links.js:189)
- UI-29: If the check fails, the whole page is replaced by the error. (inferred from the code: users/frontend/contact-links.js:190)
- UI-29: The empty grid says "No login to show." It does not say what the chosen view would hold. (inferred from the code: users/frontend/contact-links.js:158)
- UI-16: The Link column joins a login's mentor profiles with commas. (inferred from the code: users/frontend/contact-links.js:147)

## Server Administration (`/servers/`)
- Not checked on screen: switched off on the local copy. Only the "Message" pop-up "Server Administration is not switched on." and a blank page with "Return to the sign-in page" were seen (Shared pieces 4); the member is signed in, so the link points the wrong way. (seen on screen)

### The page as a whole

- UI-18 and UI-8: Every refusal and failure on the page is written into one red line above the list, which has `role="status"` and the class `sv__notice`, so the bridge does not catch it. This covers "Only a CRM administrator can run an action on a server.", "Choose a server in the list first: click its row." and the failures of Make a new code, Link to a droplet and the 30-second refresh. A refusal under UI-8 must be a pop-up. The red line sits above the grid and toolbar, where the member may not look after pressing a button at the right. (inferred from the code: servers/frontend/app.js:60, app.js:61, app.js:152, app.js:541, app.js:716, app.js:740, app.js:712, servers/frontend/index.html:37)
- UI-32: Every date and time is formatted by hand with `toLocaleString`, with seconds. Performance says "Times are UTC.". The rule wants the member's date format and local time. Deferred by choice 26. (inferred from the code: servers/frontend/app.js:99, app.js:104, app.js:494)
- UI-27: The hosting strip and the Actions tab name settings by their place in System Settings with a dash ("System Settings, Server Administration — DigitalOcean token"). They show "commit abc1234" and DigitalOcean's raw phase words. The Set up panel names a repository file ("The staff guide, server-administration.md, explains each step"). These are internal words. (inferred from the code: servers/frontend/app.js:294, app.js:307, app.js:287, app.js:602)
- UI-27: "could not be read just now" uses the filler word "just". (inferred from the code: servers/service.py:281)
- UI-3: The Add Server box's hint and its message name an organisation: "such as Cleveland production CRM". The server's own refusal does the same. (inferred from the code: servers/frontend/app.js:685, app.js:691, servers/service.py:92)

### The list of servers (`/servers/`)

- UI-17: The Set up panel lists every step as a numbered checklist, with the done ones struck through and the next one in bold. The rule wants a guided setup to show one step at a time, saying what it is, why it matters and how to do it. In doubt, because the steps are done elsewhere (System Settings, the server's own shell). (inferred from the code: servers/frontend/app.js:258)
- UI-7: The Set up panel's title is followed by a sentence about the panel ("Each step below is checked as it is done …"). (inferred from the code: servers/frontend/app.js:264)
- UI-27: The Set up panel's title, "Set up — 1 of 3 still to do", sets an aside off with a dash. (inferred from the code: servers/frontend/app.js:263)
- Pass, in doubt: the empty grid says "No server is listed yet. Click Add Server.", which names the first action, as UI-29 wants. (inferred from the code: servers/frontend/index.html:68)

### One server (`/servers/?server=<id>`)

- UI-24: The Details panels show each label to the left of its value (`dl` in two columns), with the value in ordinary text. The rule wants the label above in small grey text and the value below, semibold. (inferred from the code: servers/frontend/app.js:349, servers/frontend/styles.css:140)
- UI-36: The open tab (Details, Performance, Actions, Logs and security) is not part of the page's address. A reload or Back lands on Details. (inferred from the code: servers/frontend/app.js:778)
- UI-16: "CRM administrator accounts" lists every name in one comma-separated line. (inferred from the code: servers/frontend/app.js:661)
- UI-29: When the Performance charts or the action history cannot be read, a red line of the server's words is added, with no Try again. (inferred from the code: servers/frontend/app.js:529, app.js:628)
- UI-27: "Not read yet (agent 1.1.0 or newer)." asks the member to know agent versions. Better: "Not read yet. Reinstall the agent to read it." (inferred from the code: servers/frontend/app.js:646, app.js:661)
- Pass, in doubt: UI-25 asks for a View screen where a grid's rows can be viewed and edited. A server is never edited, and its Details tab is already arranged by hand into panels (Status, The server, The CRM, Containers, DigitalOcean), so it is not listed as a missing View screen.

### Server pop-ups (Add Server, Make a new code, Link to a droplet, Remove this server, Run an action ▾)

- UI-18: Cancel and Close are pale navy second buttons, not grey. Deferred by choice 8. (inferred from the code: servers/frontend/app.js:84, app.js:679)
- UI-18: Remove's main button, "Remove", is gold. Choice 10 makes a danger action red, and Enter must never run it. The button should name what it does, *Remove server*. (inferred from the code: servers/frontend/app.js:743)
- UI-18: The pop-up is at most 46 rem wide and scrolls as one, so its title and buttons can scroll away. Deferred by choice 8. (inferred from the code: servers/frontend/styles.css:213)
- Pass, in doubt: Run an action ▾ keeps every action clickable, including one switched off on that server, which is labelled "(off on this server)". Each action opens a pop-up that asks for the server's name to confirm. (inferred from the code: servers/frontend/app.js:536, app.js:541)

## Request a Mentor (client intake, `/client-intake/`)

This form has its own copy of the wizard in `app.js` rather than using `wizard.js`, so its copies of the shared faults are listed here.

### The form, steps 1 to 4 (About You, Your Mentoring Request, Your Business, Review & Submit)

- ~~UI-7: a purpose sentence sits under the page title ("Tell us about you and your business, and what you'd like help with. It takes a few minutes."). The rule wants the title, then the content. (inferred from the code: forms/client_intake/frontend/index.html:19)~~ Struck: ruled by question 32 (Doug, 12-10-26, option A): a public form's one-sentence introduction is allowed.
- UI-28: required fields are marked with a red asterisk, not the word "Required" after the label; the asterisk has no spoken name, so a screen reader reads "star" (UI-34). (inferred from the code: forms/client_intake/frontend/index.html:55)
- UI-34: in Areas of Mentoring the label points at the filter box, and the 30-odd checkboxes have no group name (no fieldset and legend), so a screen reader does not say what the boxes are for. (inferred from the code: forms/client_intake/frontend/index.html:93)
- UI-27: the label "Area(s) of Mentoring" uses a bracketed plural; the rule wants plain words, such as "Areas of mentoring". (inferred from the code: forms/client_intake/frontend/index.html:93)
- UI-29: typing in the areas filter with no match shows only "No areas match …", with no Clear search button. The rule wants what was searched and a way back. (inferred from the code: forms/client_intake/frontend/index.html:99)
- ~~UI-8: Industry Subsector is a disabled drop-down list until a sector is chosen. The rule wants every control active, with a message naming what to choose first. (inferred from the code: forms/client_intake/frontend/index.html:152, forms/client_intake/frontend/app.js:195)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- ~~UI-8: Back is hidden on step 1, Next is hidden on the last step and Submit Request is hidden until the last step. See Questions for Doug. (inferred from the code: forms/client_intake/frontend/app.js:225)~~ Struck: ruled by question 33 (Doug, 12-10-26, option A): a wizard's Back, Next and Submit by step are outside UI-8.
- UI-27: the submit button reads "Submit Request"; the rule wants a verb saying what it does, such as "Send my request", never "Submit". (inferred from the code: forms/client_intake/frontend/index.html:187)
- UI-18: the step messages ("Please complete the highlighted fields before continuing.") do not say which fields, so the pop-up does not say why or what to do next. (inferred from the code: forms/client_intake/frontend/app.js:272) Under question 28 the message stays on the page; it must still name the fields.
- UI-34: the error is focused and then hidden by the bridge, so when the message pop-up closes the keyboard returns to a hidden paragraph, not to the Next button. (inferred from the code: forms/client_intake/frontend/app.js:283)
- UI-29: a refused submission shows the server's raw words, such as "email: value is not a valid email address", or "The server rejected the submission (HTTP 500) without a reason". The rule wants plain words and a reference, never technical detail. (inferred from the code: forms/client_intake/frontend/app.js:446)
- UI-27: the slow-connection message is set off with a dash ("This is taking longer than expected — your connection may be slow."). (inferred from the code: forms/client_intake/frontend/app.js:467)
- ~~UI-16: on Review & Submit, "Areas of mentoring" joins every chosen area with commas on one line; the rule wants one per line. (inferred from the code: forms/client_intake/frontend/app.js:315)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- ~~UI-24: on Review & Submit an empty answer shows "—"; the rule wants "Not set" in pale italics. (inferred from the code: forms/client_intake/frontend/app.js:299)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- UI-27: the review labels are fragments ("How heard", "Zip", "Needs"); the rule wants the member's full words, such as "How you heard about us". (inferred from the code: forms/client_intake/frontend/app.js:309)
- Pass in doubt: the ZIP code box takes a pasted address and lifts the ZIP code out (UI-13); the form asks for no street. (inferred from the code: forms/client_intake/frontend/app.js:482)
- Seen with nobody signed in, at full width only: Request a Mentor, Become a Mentor, Request Information, Become a Partner and Become a Sponsor all open on their first step with full-width boxes, red asterisks, a purpose line under the title and pale step names, as the code half says. F1 opens the staff Help pop-up on them (Shared pieces 11). Not submitted. (seen on screen)
- Not checked: the 1,000- and 700-pixel views of the public forms (the browser refused the narrow-width frame), and every later step and result page, which need typing or a submission.

### The result page ("Thank you.")

- Pass in doubt: the thank-you page replaces the form and shows the reference number to keep. A finished public form changing to its result is not a page message, so UI-18 is not read as applying. (inferred from the code: forms/client_intake/frontend/index.html:192)

## Request Information (`/info-request/`)

### The form

- ~~UI-7: a purpose sentence sits under the page title ("Curious about … Tell us a little about yourself …"). (inferred from the code: forms/info_request/frontend/index.html:18)~~ Struck: ruled by question 32 (Doug, 12-10-26, option A): a public form's one-sentence introduction is allowed.
- UI-3: the "How did you hear" list is written into the page and names Cleveland's acronym: "CBM client or volunteer". Every other chapter shows "CBM". The rule wants the `{{abbr}}` token; this list is not CRM data. (inferred from the code: forms/info_request/frontend/app.js:9)
- UI-28: required fields carry a red asterisk, and the one optional field says "(optional)". The rule wants "Required" in words and an unmarked field to mean optional. (inferred from the code: forms/info_request/frontend/index.html:38, forms/info_request/frontend/index.html:52)
- UI-18: the error "Please complete the highlighted fields." does not say which fields. (inferred from the code: forms/info_request/frontend/app.js:35) Under question 28 the message stays on the page; it must still name the fields.

### The result page ("Thank you.")

- Pass in doubt: as for Request a Mentor. (inferred from the code: forms/info_request/frontend/index.html:82)

## Get our newsletter (`/newsletter/`)
- Not checked on screen: `/newsletter/` answers the raw JSON `{"detail":"Not Found"}` on the local copy, because the form is switched off there. UI-29: a visitor with an old link sees that raw text. (seen on screen)

### The form

- ~~UI-7: a purpose sentence sits under the page title ("News, free workshops and stories from …, by email."). (inferred from the code: forms/newsletter/frontend/index.html:18)~~ Struck: ruled by question 32 (Doug, 12-10-26, option A): a public form's one-sentence introduction is allowed.
- UI-28: required fields, and the consent checkbox, carry a red asterisk, not "Required" in words. (inferred from the code: forms/newsletter/frontend/index.html:37, forms/newsletter/frontend/index.html:50)

### The result page ("You're signed up")

- Pass in doubt: "You're signed up" with no exclamation mark was read as plain, not cheerleading (UI-27). (inferred from the code: forms/newsletter/frontend/index.html:64)

## Become a Partner (`/partner/`)

### The form, steps 1 to 3 (Your Organization, Your Contact Info, Partnership Details)

- ~~UI-7: a purpose sentence sits under the page title ("Interested in partnering with …?"). (inferred from the code: forms/partner/frontend/index.html:18)~~ Struck: ruled by question 32 (Doug, 12-10-26, option A): a public form's one-sentence introduction is allowed.
- UI-28: required fields carry a red asterisk and the optional phone says "(optional)". (inferred from the code: forms/partner/frontend/index.html:47, forms/partner/frontend/index.html:75)
- UI-34: "What could your organization offer?" is a label tied to no control, and its checkboxes have no group name, so a screen reader does not say what they are for. (inferred from the code: forms/partner/frontend/index.html:89)
- UI-27: the submit button reads "Submit Application"; the rule wants a verb saying what it does, such as "Send application". (inferred from the code: forms/partner/frontend/index.html:107)
- UI-18: the step error "Please complete the highlighted fields before continuing." does not say which fields. (inferred from the code: forms/partner/frontend/app.js:60) Under question 28 the message stays on the page; it must still name the fields.

### The result page ("Thank you.")

- Pass in doubt: as for Request a Mentor. (inferred from the code: forms/partner/frontend/index.html:111)

## Become a Sponsor (`/sponsor/`)

### The form, steps 1 to 3 (Your Organization, Your Contact Info, Your Message)

- ~~UI-7: a purpose sentence sits under the page title ("Interested in sponsoring …?"). (inferred from the code: forms/sponsor/frontend/index.html:18)~~ Struck: ruled by question 32 (Doug, 12-10-26, option A): a public form's one-sentence introduction is allowed.
- UI-28: required fields carry a red asterisk and the optional phone says "(optional)". (inferred from the code: forms/sponsor/frontend/index.html:47, forms/sponsor/frontend/index.html:75)
- UI-27: the submit button reads "Submit Application". (inferred from the code: forms/sponsor/frontend/index.html:103)
- UI-18: the step error "Please complete the highlighted fields before continuing." does not say which fields. (inferred from the code: forms/sponsor/frontend/app.js:32) Under question 28 the message stays on the page; it must still name the fields.

### The result page ("Thank you.")

- Pass in doubt: as for Request a Mentor. (inferred from the code: forms/sponsor/frontend/index.html:107)

## Become a Mentor (volunteer, `/volunteer/`)

### The form, steps 1 to 4 (About You, Background, Expertise, Review & Submit)

- ~~UI-7: a purpose sentence sits under the page title ("Volunteer your experience to help local small businesses succeed. This takes a few minutes."). (inferred from the code: forms/volunteer/frontend/index.html:19)~~ Struck: ruled by question 32 (Doug, 12-10-26, option A): a public form's one-sentence introduction is allowed.
- UI-27: the browser tab reads "Volunteer / Become a Mentor" while the page says "Become a Mentor"; the rule wants one name per thing. (inferred from the code: forms/volunteer/frontend/index.html:7)
- UI-28: required fields carry a red asterisk, not "Required" in words. (inferred from the code: forms/volunteer/frontend/index.html:48)
- ~~UI-4: the Middle Initial box, which holds one letter, is as wide as the First Name box; with the width cap gone it spans half the window. The rule wants each field sized to what it holds. (inferred from the code: forms/volunteer/frontend/index.html:52)~~ Struck: covered by Shared pieces 66 as restated by question 5; the box no longer spans half the window once the column is back.
- ~~UI-20: Upload Resume is the browser's own "Choose File" control, not a proper button such as "Upload a resume" (as found on My Mentor Profile). (inferred from the code: forms/volunteer/frontend/index.html:115)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- ~~UI-18: a resume over 5 MB is refused with a line written on the page under the box ("That file is larger than 5 MB …"). The line is a help paragraph, not an alert, so the bridge does not catch it, and no screen reader hears it (UI-34). The rule wants a pop-up. (inferred from the code: forms/volunteer/frontend/app.js:103, forms/volunteer/frontend/index.html:116)~~ Struck: ruled by question 28 (Doug, 12-10-26, option B): public pages show a problem on the page, beside its field or button, and the bridge does not run there.
- ~~UI-8: once six choices are ticked in Industry Experience or Areas of Expertise, every other box becomes disabled, with no message. The rule wants the boxes left active and a pop-up saying "Choose up to 6" when a seventh is ticked. (inferred from the code: forms/volunteer/frontend/app.js:79)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- UI-34: in Industry Experience, Areas of Expertise and Fluent Languages the label points at the filter box, and the checkboxes have no group name. (inferred from the code: forms/volunteer/frontend/index.html:134, forms/volunteer/frontend/index.html:141, forms/volunteer/frontend/index.html:148)
- UI-29: each of the three filters, with no match, shows only "No … match …", with no Clear search button. (inferred from the code: forms/volunteer/frontend/index.html:138)
- UI-27: the submit button reads "Submit Application". (inferred from the code: forms/volunteer/frontend/index.html:179)
- UI-29: a resume of a type the server refuses comes back in raw words: "resume.content_type: Value error, unsupported resume type: …". (inferred from the code: forms/volunteer/schemas.py:42)
- ~~UI-16: on Review & Submit, Industries, Areas of expertise and Languages each join their choices with commas on one line. (inferred from the code: forms/volunteer/frontend/app.js:165)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- ~~UI-24: on Review & Submit an empty answer shows "—", not "Not set". (inferred from the code: forms/volunteer/frontend/app.js:159)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- UI-27: the review labels are fragments ("Why volunteer", "Employed", "How heard", "Zip"). (inferred from the code: forms/volunteer/frontend/app.js:157)
- Pass in doubt: Street takes a pasted address and lifts the ZIP code out, keeping the city and state in Street because the form asks for neither (UI-13). (inferred from the code: forms/volunteer/frontend/app.js:118)

### The result page ("Thank you.")

- Pass in doubt: as for Request a Mentor. (inferred from the code: forms/volunteer/frontend/index.html:183)

## Survey pages (`/survey/{token}`)

One page serves every survey purpose: the Business Evaluation, the intake survey ("Tell us about your business") and the feedback surveys ("Your feedback"). The words each purpose supplies were read too.

### Opening the page ("Loading your surveys…")

- UI-29: "Loading your surveys…" stays for as long as the request hangs; the rule wants the failure message, with Try again, after about 20 seconds. (inferred from the code: surveys/frontend/index.html:25, surveys/frontend/app.js:58)
- UI-29: when the page cannot load, the message opens in a pop-up and, once closed, leaves an empty page under the title. The rule wants what happened, Try again and a reference in place of the page. (inferred from the code: surveys/frontend/app.js:62)
- UI-27: the server's "The service is not available just now." uses "just", which the rule bans; choice 36 removed "just now" elsewhere. (inferred from the code: surveys/router.py:82, surveys/router.py:314)

### Before you start (the consent step)

- Pass in doubt: the consent box's error is a `.form-error`, so the bridge raises it as a pop-up. (inferred from the code: surveys/frontend/index.html:42)

### Your surveys (the list, and the offer of more surveys)

- ~~UI-20: each survey row has a full-size Start, Continue or View button among the content; the rule wants compact buttons there. Each row's Start is gold, so a list of three new surveys has three gold buttons (choice 4 defers "only gold for the main action" to phase 6). (inferred from the code: surveys/frontend/app.js:92)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- ~~UI-9: "Choose areas after all", shown after the member declines more surveys, is a link that opens the area picker, an action styled as a link. (inferred from the code: surveys/frontend/index.html:68, surveys/frontend/app.js:177)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- ~~UI-18: choosing more than three areas writes advice on the page ("You chose 5 areas. Most people finish two or three at a time.") in a hint line the bridge does not catch. (inferred from the code: surveys/frontend/index.html:78, surveys/frontend/app.js:157)~~ Struck: ruled by question 28 (Doug, 12-10-26, option B): public pages show a problem on the page, beside its field or button, and the bridge does not run there.

### One survey, a section at a time

- UI-28: a required question is marked with a red asterisk, not "Required" in words. (inferred from the code: surveys/frontend/app.js:357)
- ~~UI-8: Submit survey is hidden until the last section, and shows on every section only after a refused submit (Doug's choice B, 11-13-26, made before UI-8 was written down here). See Questions for Doug. (inferred from the code: surveys/frontend/app.js:265)~~ Struck: ruled by question 33 (Doug, 12-10-26, option A): a wizard's Back, Next and Submit by step are outside UI-8.
- ~~UI-18: once every missing answer is filled in, "Every question that needs an answer has one. You can submit the survey now." is written on the page in a hint line the bridge does not catch. (inferred from the code: surveys/frontend/app.js:312)~~ Struck: ruled by question 28 (Doug, 12-10-26, option B): public pages show a problem on the page, beside its field or button, and the bridge does not run there.
- ~~UI-18: a failed save writes a warning in the status line under the buttons ("Not saved yet: no connection. We will try again."). Choice 7 defers status lines, but this one is a warning, not a success. (inferred from the code: surveys/frontend/app.js:504, surveys/frontend/app.js:514)~~ Struck: ruled by question 28 (Doug, 12-10-26, option B): public pages show a problem on the page, beside its field or button, and the bridge does not run there.
- ~~UI-16: after a refused submit, the message names the sections with missing answers joined by commas ("1 in About you, 2 in Your market, 1 in …"). (inferred from the code: surveys/frontend/app.js:318)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- UI-29: the server's "That could not be read." says neither what went wrong nor what to do. (inferred from the code: surveys/router.py:193, surveys/router.py:266, surveys/router.py:302)
- UI-29: an offer the purpose refuses is answered with the raw exception text. (inferred from the code: surveys/router.py:310)
- Pass in doubt: "← Back to your surveys" is a link that saves and returns to the list; it reads as navigation (UI-30's "← Back to …"). (inferred from the code: surveys/frontend/index.html:88)
- Pass in doubt: "Please choose no more than N." and "This question needs an answer." sit under their own question, as UI-28 allows beside a field. (inferred from the code: surveys/frontend/app.js:458, surveys/frontend/app.js:552)

### A submitted survey, read only

- UI-16: a multiple-choice answer joins its choices with semicolons on one line. (inferred from the code: surveys/frontend/app.js:270)
- UI-32: a money answer is formatted by hand with `toLocaleString`, not the shared formatting functions. (inferred from the code: surveys/frontend/app.js:271)
- UI-24: the question is bold and the answer plain, the opposite of labels receding and values standing out, and "Not answered" is plain text, not pale italics. See Questions for Doug on UI-15. (inferred from the code: surveys/frontend/app.js:277, surveys/frontend/styles.css:25, surveys/frontend/styles.css:57)

### Thank you

- Pass in doubt: "Thank you" with the reference to the survey and a Back to your surveys button. (inferred from the code: surveys/frontend/index.html:112)

### This link is no longer valid

- UI-27: the page's tab title reads "Business Evaluation" for every survey purpose, and it tells the person to "contact your mentor" even for a feedback survey. (inferred from the code: surveys/frontend/invalid.html:8, surveys/frontend/invalid.html:16)
- Seen with a made-up link: the page says "This link is no longer valid" and "Please contact your mentor at Business Mentors Association, who can send you a new one." It names the chapter from the settings and passes UI-3 and UI-29. In doubt: it is drawn in a different typeface from every other page. The rest of the survey pages are not checked: they need a valid link. (seen on screen)

## Password pages (`/password/{token}`)
- Not checked on screen: `/password/…` answers the raw JSON `{"detail":"Not Found"}` on the local copy (switched off), so even the error page could not be seen. (seen on screen)

### Choose your password

- UI-29: "Loading…" stays for as long as the request hangs, with no limit. (inferred from the code: passwords/frontend/index.html:20)
- UI-29: when the page cannot load, the message opens in a pop-up and, once closed, leaves an empty page under the title, with no Try again. (inferred from the code: passwords/frontend/app.js:15)
- UI-28: both password boxes carry a red asterisk, not "Required" in words. (inferred from the code: passwords/frontend/index.html:32, passwords/frontend/index.html:36)
- ~~UI-16: a refused password lists every problem joined by semicolons ("The password was not set: it needs at least 10 characters; it needs at least 1 digit; …"). The rule wants one per line. (inferred from the code: passwords/service.py:268)~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.
- UI-27: "The service is not available just now." uses "just". (inferred from the code: passwords/router.py:55, passwords/router.py:60, passwords/router.py:95)
- Pass in doubt: "Go to sign in" is a link styled as a button; it goes to another page, which the rule allows (UI-9). (inferred from the code: passwords/frontend/index.html:51)

### This link is no longer valid

- Pass in doubt: plain words and a way forward (the sign-in page link and "ask an administrator"). (inferred from the code: passwords/frontend/invalid.html:18)

## Shared pieces

Failures in `frontend/shared/…` and the server pieces every page uses. Each one is listed once here and not on each page. The nine readers found 83 lines here; after duplicates are removed, 74 remain. The group numbers in brackets say which readers found each line.

### The page-message bridge (`frontend/shared/dialog.js`, choice 5)

1. UI-18: The bridge misses most message lines. It catches `role="alert"`, `.form-error`, and classes containing `--error` or `__error`. Pages write their failures and warnings into `role="status"` lines with `is-error` or `is-warn`, `--warn`, `--ok`, `-error`, `__msg`, `__note--bad`, `__rowmsg` or a `__notice` class. So nearly every refusal, failed save and warning in Client, Partner and Funder Management, Client Administration, Mentor Administration, My Mentor Profile, Submission Admin, the activity page, Analytics, Event Administration's warnings, Chapter News, Marketing Management, Training, System Settings, Server Administration, the home page and My settings stays as text on the page. The rule wants a pop-up. One shared fix: pages add a `data-cbm-message` mark to such lines, and the bridge watches that mark. (inferred from the code: frontend/shared/dialog.js:256) [1, 2, 3, 5, 7, 8]
2. UI-18: The bridge hides the whole region and shows only its text in a pop-up that has nothing but Close. Buttons, links and lists inside the region are lost. There are four cases. The sign-in box's warning "2 open tabs are signed in as someone else" loses *Sign in anyway* and *Cancel*, so a member with other tabs open cannot sign in from the home page. A course's "Still to do" list becomes one run-on line with no links. A course's *Reload this page* button stays hidden. User Administration's *Open X in Mentor Administration* link is dropped. The rule wants a pop-up that carries the message's own buttons and says what to do next. (inferred from the code: frontend/shared/dialog.js:256, 260, 269, 270; dialog.css:111; signin.js:91) [1, 8]
3. UI-18: The bridge opens a new pop-up each time a watched region is drawn again or its text changes. System Settings' confirm-or-revert countdown therefore stacks a new pop-up every second and hides *It works — keep it*, so the change cannot be confirmed and reverts. Marketing Management's Calls side panel shows the same message again on each redraw. The rule wants one pop-up at a time. (inferred from the code: frontend/shared/dialog.js:258-273, 263, 267) [7, 8]
4. UI-29: A whole-page failure line (`role="alert"`) is moved into a pop-up and hidden. After Close, the page is blank apart from its sign-in link. This happens on every Workspace Directories page and on My Email. The rule wants the failure screen in place of the page: what happened, **Try again**, **Home** and a reference to copy. (seen on screen; code: frontend/shared/dialog.js:258-273) [4]
5. ~~UI-34: When the page has just put the focus on its message, as every public form does, the bridge records that message as the pop-up's opener and then hides it. On close, the focus goes back to a hidden element and is lost. (inferred from the code: frontend/shared/dialog.js:66, 172) [9]~~ Struck: ruled by question 28 (Doug, 12-10-26, option B): public pages show a problem on the page, beside its field or button, and the bridge does not run there.
6. UI-18: A bridged pop-up carries only the page's own sentence, so it seldom says what happened, why, and what to do next. (inferred from the code: frontend/shared/dialog.js:270) [8]
7. ~~UI-18: In a form shown inside a chapter website's frame, the frame grows to the whole form's height. The message pop-up opens at the frame's centre, which can be far above or below what the visitor sees. (inferred from the code: frontend/shared/dialog.js:190, website/static/frame.js:22) [9]~~ Struck: ruled by question 28 (Doug, 12-10-26, option B): public pages show a problem on the page, beside its field or button, and the bridge does not run there.
8. ~~UI-18: The bridge's pop-up is titled "Message", but choice 5 says "Please note". See Questions for Doug. (inferred from the code: frontend/shared/dialog.js:270) [1, 3, 5, 6, 7, 8, 9]~~ Struck: ruled by question 1 (Doug, 12-10-26): "Message" stays.

### The shared header, menu and Help (`frontend/shared/header.js`, `header.css`)

9. UI-30: The menu's **My Settings** uses `location.href`. From the home page, it replaces the home page in the home tab. (inferred from the code: frontend/shared/header.js:181) [1]
10. UI-8: Folding away an old page's "Signed in as" corner also removes every action button inside it, unless the button is marked `data-cbm-menu-item`. On Event Administration, **Website preview** and **Email templates** disappear. The fold should take only the sign-in text, Sign out and Home. (inferred from the code: frontend/shared/header.js:523-527; events/frontend/index.html:37-46) [6]
11. UI-30: F1 opens the staff Help pop-up on every page, including the public forms, survey pages and password pages, because the key is handled before the page is checked for being a staff page. A member of the public then sees the Documentation Center, the Training Center and About. The switches also load the header, copy and format scripts on public pages. (seen on screen; code: frontend/shared/header.js:143) [9]
12. UI-33: Help's requests skip the sign-in watch (`realFetch`). An ended sign-in therefore shows the raw "Not authenticated." instead of the Sign in again pop-up. (inferred from the code: frontend/shared/header.js:298, 304) [1]
13. UI-1: The switches put `dialog.js`, `header.js`, `format.js`, `copy.js` and `viewscreen.js` at the end of the head, so they run before `busy.js` on every page. `header.js` also keeps an unwrapped `fetch` of its own. (inferred from the code: core/branding.py:170, 225) [9]
14. UI-34: The menu items remove the focus ring (`outline: none`) and show a pale background instead. The rule wants a navy ring that is never removed. (inferred from the code: frontend/shared/header.css:55) [1, 8]
15. UI-34: The caret beside the member's name and the "Training sign-in" tag are 12 pixels. The rule's floor is 13 pixels. (inferred from the code: frontend/shared/header.css:37, 49) [1, 8]
16. UI-19: The drafts reminder's Dismiss removes the reminder even when deleting the drafts fails, because those failures are swallowed. The rule wants a failed dismissal said in a pop-up, with the reminder kept. (inferred from the code: frontend/shared/header.js:649) [1]
17. UI-27: The Sign in again pop-up reads "Sign in again to continue; nothing on this page is lost.", which joins two ideas with a semicolon. (inferred from the code: frontend/shared/header.js:95) [1]
- 17a. UI-30: An application's **← Back to …** names the last application the member visited, not the page it was opened from: My Mentor Profile read "← Back to Client Management" and Ambassador Activity "← Back to My Mentor Profile", though each was opened directly. The rule wants Back to name the place it returns to, and an application opened from the home page to carry Home. (seen on screen)

### The training reminder (`frontend/shared/look.css`)

18. UI-34 and choice 2: The reminder's buttons have 12-pixel text. Choice 2 says compact buttons have 13-pixel text. (inferred from the code: frontend/shared/look.css:148) [8]

### The sign-in box (`frontend/shared/signin.js`)

19. UI-34: The Show password button is taken out of the Tab order (`tabindex="-1"`), so a keyboard user cannot reach it. (inferred from the code: frontend/shared/signin.js:84) [1] Held 12-11-26: this contradicts Doug's ruling of 10-11-26 ("Tab on the sign-in form goes Username -> Password -> Sign in; the Show button beside the password is reached by mouse only"), which `tests/test_portal.py` guards. See question 42.
20. UI-9: **Show** is a button styled as a link. "Forgot your password?" and "← Back to sign in" are links that act on the box rather than going to another page. (inferred from the code: frontend/shared/signin.js:84, 102, 120) [1]
21. UI-27, in doubt: "Use your CRM username and password." names the system. UI-29's own example also says "the CRM". (inferred from the code: frontend/shared/signin.js:79) [1]

### The panel standard (`frontend/shared/panel.css`)

22. UI-34: The section label (12 px), the count pill (11 px), the kind chip (12 px) and the status pill (12 px) are under 13 pixels. They appear on the home page and on every reworked screen. (inferred from the code: frontend/shared/panel.css:71, 84, 118, 127) [1]

### The shared grid (`frontend/shared/grid.css`)

23. UI-9: The grid footer's *Reset columns*, *Clear sort* and *Clear selection* are underlined blue text styled as links. (seen on screen; code: frontend/shared/grid.css:29) [3]

### The email composer (`frontend/shared/compose.js`, `compose.css`)

24. UI-18: The foot puts **Cancel** first and **Send** last, so Send is rightmost. The rule wants Cancel or Close rightmost. (inferred from the code: frontend/shared/compose.js:902) [2]
25. UI-18: When sending is off, the composer shows a note and a bare **OK**. The rule wants a named action or **Close**. (inferred from the code: frontend/shared/compose.js:1324) [2]
26. UI-18 and UI-4: The composer's own shell, used by a host with no dialog of its own, has an × in the corner, closes on a click outside, and is capped at 30rem. (inferred from the code: frontend/shared/compose.js:266, 275; compose.css:16) [2]
27. UI-18 and choices 9 and 10: In the composer's own discard question, **Discard draft** is a plain second button and **Keep writing** is the gold main action. The choices want "Keep editing" grey and rightmost, and the discard red. (inferred from the code: frontend/shared/compose.js:380) [2]
28. UI-9: **Cc**, **Bcc**, **All**, **None** and **Start fresh** are underlined blue text that act on the form. (inferred from the code: frontend/shared/compose.js:437, 479, 998; compose.css:84) [2]
29. UI-16: A bad address list reads "These don't look like email addresses: a, b, c — fix or remove them." on one line. (inferred from the code: frontend/shared/compose.js:1331) [2]
30. UI-27: "Sending isn't available yet — the email integration hasn't been enabled for this deployment." uses internal words and a dash aside. "The message WAS sent, but recording it in the CRM failed." shouts in capitals. (inferred from the code: frontend/shared/compose.js:1320, 1447) [2]

### The detail renderer, Edit pop-up and View screen (`detail-render.js`, `editform.js`, `viewscreen.js`)

31. UI-32: `fmtDate` returns the CRM's raw `2026-12-09`, and `fmtDateTime` formats by hand with `toLocaleString`. This serves the directory grids, previews and pop-ups, the Contact Overview and Client Administration's mentor pop-up. Deferred by choice 26. (inferred from the code: frontend/shared/detail-render.js:15-22) [3, 4]
32. UI-24 and UI-25: `panelsInto` draws a CRM layout as two columns with each label beside its value, shows an empty value as "—" instead of "Not set", and leaves empty fields out. Every record drawn through it fails until it has a designed View screen. (inferred from the code: frontend/shared/detail-render.js:38, 54-68) [3, 4]
33. UI-11: In the shared Edit pop-up, a date-only field is the browser's raw date box. A date-and-time field falls back to the same box when `datetime.js` is not on the page, and the pilot switch does not add it. (inferred from the code: frontend/shared/editform.js:78-84, core/branding.py:302) [4]
34. UI-28: In the shared Edit pop-up, a single-choice field with more than about ten options is a plain drop-down with nowhere to type, and a multi-choice field is a wall of checkboxes. The Company's Industry is one of these. (inferred from the code: frontend/shared/editform.js:62-75) [4]
35. UI-16: The View screen's People summary and its multi-value header facts join three or more names with commas. (inferred from the code: frontend/shared/viewscreen.js:111, 173-175) [4]
36. UI-25: A yes-or-no field reads "Yes" or "No". The rule wants words such as "Training completed ✓". (inferred from the code: frontend/shared/viewscreen.js:83-85) [4]

### The phone formatter (`frontend/shared/phone-format.js`)

37. UI-32 and UI-21: Phone numbers are written "(216)-555-1234", with a dash after the area code. The rules want "(216) 555-0123". (seen on screen; code: frontend/shared/phone-format.js:18) [3]

### The History panel (`frontend/shared/history.js`, `history.css`)

38. UI-11: The From and To filters are the browser's raw date boxes. This affects the activity page and every History tab. (seen on screen; code: frontend/shared/history.js:153-154) [5]
39. UI-32: The When column is formatted by hand with `toLocaleString`. (seen on screen; code: frontend/shared/history.js:56-61) [3, 5]
40. UI-29: A failed load shows raw text in the panel's message line, with no **Try again**. "No change matches these filters." has no **Clear filters** beside it. (inferred from the code: frontend/shared/history.js:208, 251) [5]
41. UI-20: "Clear filters" is a white button with a navy border, an outline only. (seen on screen; code: frontend/shared/history.css:7) [5]
42. UI-27: "Old and new values were not recorded for this change — only which fields changed." has a dash aside. (inferred from the code: frontend/shared/history.js:99-100) [5]

### The Feedback panel (`frontend/shared/feedback.js`)

43. UI-32: Dates are formatted by hand. (inferred from the code: frontend/shared/feedback.js:37) [3]

### Analytics panels and drill-down (`charts.js`, `charts.css`, `analytics-drill.js`)

44. UI-6: A panel card's head is plain navy text on white, not the navy band `#D6E1EE`. This shows on the dashboards and on every record's Analytics tab. (seen on screen; code: frontend/shared/charts.css:88-89) [5]
45. UI-29: A panel whose metric failed shows the server's raw error, with no **Try again**. An empty panel says "No data." or "Nothing to show." as a fragment. (seen on screen; code: frontend/shared/charts.js:189, 409, 541-542) [5]
46. UI-16: "Not filtered by A, B, C" sits on one line. (inferred from the code: frontend/shared/charts.js:559) [5]
47. UI-32: Numbers and percentages are formatted by hand, and percentages keep one decimal place. (inferred from the code: frontend/shared/charts.js:33-38) [5]
48. UI-20: A panel head's Other actions ▾ button is shrunk to 0.8rem text with no minimum height, under the 32-pixel compact size. (inferred from the code: frontend/shared/charts.css:162) [5]
49. UI-22: The drill-down pop-up loads its records a page at a time behind **Show more**. (inferred from the code: frontend/shared/analytics-drill.js:181-198) [5]
50. UI-18: The drill-down pop-up closes on a click outside it. (inferred from the code: frontend/shared/analytics-drill.js:82) [5]
51. UI-32 and UI-16: The drill-down formats dates by hand and joins list values with commas. (inferred from the code: frontend/shared/analytics-drill.js:38-50) [5]
52. UI-18: The failed-download pop-up's Close is gold. Close is neutral grey. (inferred from the code: frontend/shared/analytics-drill.js:239) [5]

### Chapter News and event renderers (`news.js`, `event-body.js`)

53. UI-32: The news date is formatted by hand with `toLocaleDateString`. This shows on the home page and in the publisher's preview. Deferred by choice 26. (inferred from the code: frontend/shared/news.js:37) [1, 6]
54. UI-27: A Must acknowledge item is labelled "Read & confirm", while the publisher's screen calls it "Must acknowledge". That is two names for one thing. (inferred from the code: frontend/shared/news.js:43, news/frontend/index.html:164) [6]
55. UI-32: The shared event body writes "26 September 2026", with no day of the week and no time zone. This shows on the public event page and the member's event page. (inferred from the code: frontend/shared/event-body.js:51-57) [6]

### The public form wizard (`wizard.js`, `wizard.css`, `tokens.css`, `core/app.py`)

56. UI-29: The wizard shows the server's validation reply word for word, such as "email: value is not a valid email address". A reply with no words shows as "The server rejected the submission (HTTP 500) without a reason". (inferred from the code: frontend/shared/wizard.js:158) [9]
57. UI-27 and UI-16: The server builds that reply from internal field names joined by semicolons ("zip_code: …; terms_accepted: …"). (inferred from the code: core/app.py:214) [9]
58. UI-27: "We couldn't record your submission just now — please try again in a moment." uses "just" and a dash aside. (inferred from the code: core/app.py:282) [9]
59. UI-18: A delivery failure reads "… could not be fully completed in the system of record. It has been recorded for completion." It uses jargon and gives no reference to quote. (inferred from the code: core/app.py:395) [9]
60. UI-27: "This is taking longer than expected — your connection may be slow." has a dash aside. (inferred from the code: frontend/shared/wizard.js:143) [9]
61. UI-18: "Please complete the highlighted fields." does not say which fields, why, or what to do. (inferred from the code: frontend/shared/wizard.js:61) [9]
62. ~~UI-8: The wizard hides Back on the first step, Next on the last step, and the submit button until the last step. See Questions for Doug. (seen on screen; code: frontend/shared/wizard.js:82) [9]~~ Struck: ruled by question 33 (Doug, 12-10-26, option A): a wizard's Back, Next and Submit by step are outside UI-8.
63. UI-34: A field that fails its check is marked only by a red border, with no words under it. (inferred from the code: frontend/shared/wizard.css:93) [9]
64. UI-34: The field focus outline is removed and replaced by a faint 12% navy glow. (inferred from the code: frontend/shared/tokens.css:183) [9]
65. UI-6 and UI-34: In the progress bar, the names of steps not yet reached are `#D1D5DB` on white, a contrast of about 1.5 to 1. (seen on screen; code: frontend/shared/wizard.css:28) [9]
66. UI-4, restated by question 5 (Doug, 12-10-26, option B): the public forms lost their column when the look switch removed the width cap. Restore a centred column of about 750 pixels on public forms; the full-width boxes then fill only that column. Was: with the width cap removed, every box is `width: 100%`. On a wide window, a ZIP code box stretches across half the screen. The rule wants each field sized to what it holds. (seen on screen; code: frontend/shared/tokens.css:168, look.css:169) [9]
67. ~~UI-4: The intro line and the referral or campaign banner are capped at 36rem. (inferred from the code: frontend/shared/wizard.css:14-15) [9]~~ Struck: ruled by question 5 (Doug, 12-10-26, option B): public forms keep a sized column.
68. ~~UI-24: In the Review step, the labels are bold and the values plain, which is the reverse of the rule. (inferred from the code: frontend/shared/wizard.css:88) [9]~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.

### The campaign link greeting (`frontend/shared/campaign-link.js`)

69. UI-27: "Ada — you arrived through …" has a dash aside. (inferred from the code: frontend/shared/campaign-link.js:56) [9]
70. ~~UI-20: "Not you? Clear the form" is about 26 pixels high with a thin outline. The rule wants a compact button with a fill, at least 32 pixels high. (inferred from the code: frontend/shared/wizard.css:17, campaign-link.js:71) [9]~~ Struck: ruled by question 41 (Doug, 12-10-26, option A): public pages follow only the rules their own section names.

### The Help agent (`helpdesk/agent.py`)

71. UI-27: The agent's answers come back in Markdown, and the pop-up shows the asterisks as they are. (inferred from the code: helpdesk/agent.py:74, frontend/shared/header.js) [1]

### Label size in the shared styles

72. UI-34 and UI-24, ruled by question 6 (Doug, 12-10-26): 13 pixels is the floor for labels too, so this is a failure, fixed once in `look.css` and `panel.css`. Was: UI-4, in doubt: The shared label style (`look.css`) and the View screen's labels are 12 pixels, which follows UI-24's "about 12 pixels" but falls below UI-34's 13-pixel floor. See Questions for Doug. (inferred from the code: frontend/shared/viewscreen.css:40, look.css) [4, 8]

### Not yet read in full

73. `frontend/shared/quickmail.js`, `template-door.js` and `conversation.js` are drawn inside several applications, but no reader read them in full. The rendered half covers them where they appear. [2, 5]
74. `wp-plugin/cbm-events/assets/cbm-events.js`, the public calendar's Sign Up pop-up, is copied from the marketing site and was read only for the question below. [6]

## Questions for Doug

All 41 questions were ruled by Doug on 12-10-26; each carries its ruling. The readers raised 51 questions. Where several readers asked the same thing, the questions are merged here.

1. **The bridge's title.** **Ruled 12-10-26 (Doug): option A, "Message".** Choice 5 in `prds/ui-standards-build-choices.md` is to be corrected to match; no code change. Choice 5 says the bridge's pop-up is titled "Please note", but the code says "Message" (`dialog.js:270`). Which one is meant? Seven readers raised this.
2. **Hidden while a switch is off, or while the CRM lacks a field (UI-8).** **Ruled 12-10-26 (Doug): option A.** Such an action is left out by design; UI-8 gains the sentence "An action whose feature is switched off for the chapter, or whose CRM field does not exist, is left out by design." The lines this covered are struck above. In many applications, buttons and tabs are hidden while their feature switch is off. Examples: Add a partner or Add a funder, Upload document…, + Add emails…, Login faults, Add a member, the Business profile, Mentor match and History tabs, Promote this event, Cancel event, the Campaigns tab, AI research, Assign to, and the campaign record's Audience and content and Recipients tabs. Others are hidden because the CRM lacks a field. Readers 3 and 6 treated these as "left out by design" and did not list them. Readers 2 and 7 asked instead. Should a switched-off feature stay hidden, or show and explain itself on click? (readers 2, 3, 6, 7)
3. **A menu with no permitted item (UI-8).** **Ruled 12-10-26 (Doug), with question 2:** left out by design. A Contact's **Other actions ▾** holds only **New code**, which only Marketing Management may use. Should the menu show and explain itself, or be left out for others? (reader 4)
4. **A reading width for prose (UI-4).** **Ruled 12-10-26 (Doug): option A.** UI-4 gains: "A block of running text may be held to about 75 characters a line; a field, grid or panel never is." A small box standing on its own, such as the sign-in card, is allowed too. Several places cap a paragraph's line length: the event page's summary (75 characters), the Mentor page's About text (78), System Settings' notes (68), a course's opening (38rem), public paragraphs (70 to 75), and the 420-pixel sign-in card. Is a reading width on a block of text allowed, or is it a width cap? (readers 1, 4, 6, 8)
5. **Public forms' width (UI-4).** **Ruled 12-10-26 (Doug): option B.** Public forms keep a centred column of about 750 pixels, as UI-4's second exception. The look removed the 750-pixel form column, so a public form now spans the whole window, or the whole frame on a website. Should public forms keep a sized column, or have their fields sized to content and packed across? (reader 9)
6. **Labels at 12 or 13 pixels.** **Ruled 12-10-26 (Doug): option A.** 13 pixels is the floor everywhere; UI-24 is to say "13 pixels". UI-24 says labels are "about 12 pixels", and the shared styles use 12. UI-34 says no text under 13 pixels. Which governs? (readers 4, 8)
7. **Which records open in their own tab (UI-30).** **Ruled 12-10-26 (Doug): option A.** Only client, partner and funder engagement records open in their own tab. Campaigns, leads and list members open in the same tab with ← Back to …, and their tab locks go; this overturns the tab part of ruling 130. Client Administration keeps its engagement pop-up. UI-30 names "a client, partner or funder engagement record". Partner and funder records open in their own tab today. Client Administration opens an engagement as a pop-up over its list. Marketing Management opens the list's View page (ruling 130), the campaign record and the lead's page in tabs of their own, with a lock against a second tab. Which of these keep their own tab? (readers 2, 3, 7)
8. **Overview before Details (UI-36).** **Ruled 12-10-26 (Doug): option A.** The designed View screen takes in the Overview: one Details page with the key facts, notes, next session and discussion first, then the field groups; no separate Overview tab. A submission's raw JSON moves to a support-only section at the foot. Engagement records and Submission Admin's submissions do their work on Overview. Submission Admin's Details is raw JSON kept for support. Should the designed View screen take in the Overview, or should Overview stay as a work tab after Details? (readers 2, 5) **Overturned 12-11-26 (Doug, option A) for Client, Partner and Funder Management:** Overview is its own first tab and the record opens on it, showing as much as it can without a click; Details is second, for editing. **Extended 12-11-26 (Doug, option A) to every record page:** Contacts, Companies, events and submissions keep Overview first too; UI-36 rewritten (revision 0.29).
9. **Fast queues and the pop-up rule (UI-10).** **Ruled 12-10-26 (Doug): option C.** Submission Admin's Re-drive and Approve open a confirmation pop-up (they write CRM records). Marketing Management's Review keeps typing and Enter in the row, as a recorded exception in `campaigns/CLAUDE.md`. Submission Admin's Re-drive and Approve confirm with a second click on a relabelled button. Marketing Management's Review queue qualifies a lead when Enter is pressed in its row. A pop-up for each row would slow both queues. Should either be a recorded exception? (readers 5, 7)
10. **Settings pages and UI-10 and UI-28.** **Ruled 12-10-26 (Doug): option A.** A settings page may keep its forms on the page (a named exception to UI-10). UI-28's checks still apply: "Required" in words, a check as each field is left, tidying, messages under the field. No drafts, and a password is never kept as a draft. My settings' password change and My details are forms drawn on the page. Do UI-10 and UI-28 govern a settings page? (reader 1)
11. **A Help report's success (UI-18).** **Ruled 12-10-26 (Doug): option A.** Send reads "Sent ✓" for two seconds, refusing a second click, then the report form closes back to Help; no confirmation pop-up. The form closes on Send, so there is no button left to show "Sent ✓". One choice: keep the form open with "Sent ✓" on its button for two seconds, then close it. (reader 1)
12. **The birthday greeting (UI-18).** **Ruled 12-10-26 (Doug): option A.** A celebration, outside UI-18; it still keeps UI-16, UI-27 and reduced motion (UI-34). It covers the window, closes on any click, and closes by itself after 9 seconds. Is it a pop-up under UI-18, or a celebration outside the rule? (reader 1)
13. **The notes double-click (UI-21).** **Ruled 12-10-26 (Doug): option A.** A double-click copies the notes like any value; **View** opens them. The UI-21 line stands as a failure. A double-click on the Overview's notes opens the full notes. Keep it as a recorded exception, or give the double-click back to copying? (reader 2)
14. **Cancel in the Sign in again pop-up (UI-33).** **Ruled 12-10-26 (Doug): option A.** Cancel leaves the member on the page with their typing; the next action that needs the server asks again and says why. Never a trip to the sign-in page. Cancel sends Client Administration, Mentor Administration and My Mentor Profile to the portal page, and what was typed is lost. Should Cancel leave the member on the page instead? (reader 3)
15. **The copied website page (UI-3).** **Ruled 12-10-26 (Doug): option A.** The copied fallback goes; the shared preview is the only preview and its note names the member's own chapter website from the settings; a chapter with no website gets a plain profile card. Cleveland's production then needs the shared preview switched on, or the plain card, decided at its rollout. The root `CLAUDE.md` line "keep the marked block in styles.css in sync" goes with it. My Mentor Profile's fallback preview is a word-for-word copy of Cleveland's website. Is it exempt, or should it be dropped now that the shared preview exists? (reader 3)
16. **Help text under a panel title (UI-7).** **Ruled 12-10-26 (Doug): option A.** An instruction about a field moves under that field as UI-28's one-line help, written to UI-27; a line about the whole panel goes under the panel's main field; a sentence that only says what the panel is for is deleted. UI-7 stays absolute. Some lines are instructions the member needs, such as the Personal interests hint. Should such a line move under its field as UI-28's help line? (reader 3)
17. **Wizards for administrator pages (UI-17).** **Ruled 12-10-26 (Doug): option C.** UI-17 applies to every setup, administrators' included: Email account setup and Server Administration's Set up become wizards. UI-31 applies only to grids; UI-31 is to define a grid as a table of records that can be sorted, so short lists such as the course rows are outside it. Email account setup is used once, by an administrator. Should it still become a wizard? Do UI-17 and UI-31 apply to Server Administration's Set up panel and the Training center's course rows, which are lists rather than grids? (readers 3, 8)
18. **The Mentor profile page (UI-25).** **Ruled 12-10-26 (Doug): option B.** It keeps its own look (a recorded exception to UI-6) but follows the rest of UI-25: every field marked and recorded in `directory/CLAUDE.md`, covered by the field check, and one Back. It is already a designed reading page. Should it come under UI-25's build, or be an exception like the website preview? (reader 4)
19. **A Contact's Events tab (UI-36).** **Ruled 12-10-26 (Doug): option B.** Events is a related-records tab: Details, Communications, Events, Analytics, History. Is it a work tab, before Communications, or a related-records tab, after it? (reader 4)
20. **The activity page's two sets of dates.** **Ruled 12-10-26 (Doug): option A.** On the activity page the History panel shows no date filters of its own; `frontend/shared/history.js` gains an option to hide them. Record History tabs keep theirs. The question form asks the server for a date range, and the History panel then filters by date again. Should the second set be left out there? (reader 5)
21. **Analytics' page Subtitle (UI-7).** **Ruled 12-10-26 (Doug): option A.** The editor drops the Subtitle field; stored subtitles stay but are never shown. The page editor collects a subtitle, which the header folds away. Should the field be removed? (reader 5)
22. **Internal words for authors and administrators (UI-27).** **Ruled 12-10-26 (Doug): option C.** System Settings keeps each setting's key under its label, a recorded exception to UI-27, because runbooks name settings by key. Analytics' Manage view drops its Key column and code names. Other internal words on System Settings still fail. Analytics' Manage view shows code keys and link names to authors. System Settings names each setting by its key. Are these accepted exceptions, or should a key move into the Change setting pop-up only? (readers 5, 8)
23. **The public Sign Up pop-up (UI-18).** **Ruled 12-10-26 (Doug): option B.** It keeps the marketing site's look and behaviour, a recorded exception to UI-18; its other faults are raised with the site, never fixed only in the copy. It is copied from the marketing site, which `events/CLAUDE.md` forbids restyling. Should it follow UI-18, or keep the site's look? (reader 6)
24. **A locked registration (UI-8).** **Ruled 12-10-26 (Doug): option B.** After a registration succeeds, the form is replaced by the confirmation and a **Cancel my registration** button; nothing is disabled. This replaces the lock of the 10-19-26 ruling. After a successful registration, the event page locks its fields and button, by your ruling of 10-19-26. Should that stand as a recorded exception? (reader 6)
25. **An event's Location (UI-13).** **Ruled 12-10-26 (Doug): option B.** Location stays one free-text box, outside UI-13. It is one free text box that often holds a street address. Should it take a pasted address, which would split it into address fields in the CRM? (reader 6)
26. **Copied website wording (UI-27).** **Ruled 12-10-26 (Doug): option A.** The presenting invitation is rewritten here to UI-27, and the new wording is sent to whoever runs the marketing site. The presenting invitation ("We'd love to connect", "Contact Us Today") came from the marketing site. Should it be rewritten here, or kept in step with the site? (reader 6)
27. **Test-only buttons.** **Ruled 12-10-26 (Doug): option A.** Controls shown only in dry run are outside the standard; UI-10 is to say so in one sentence. The Responses tab's Simulate buttons exist only in dry run. Do they need confirmation pop-ups? (reader 7)
28. **Public pages and UI-18.** **Ruled 12-10-26 (Doug): option B.** Public pages show a problem on the page, under its field or beside its button, a recorded exception to UI-18; the bridge is turned off on public pages. Their wording still follows UI-27. Should the postcard landing page and the public forms show a problem in a pop-up, or is a line beside the buttons acceptable on a phone? (reader 7)
29. **A note while typing.** **Ruled 12-10-26 (Doug): option A.** A field note, allowed under UI-28; it stays under the box, worded to UI-27. Ambassador Activity's "That's a member" note appears as the member types. Is it a field note (allowed), or a message for a pop-up? (reader 7)
30. **Showing a secret once (UI-21).** **Ruled 12-10-26 (Doug): option A.** UI-21 gains: "A secret is shown only where the member must copy it, once, with its own Copy button. It is never copied by a double-click and never shown again." The training course shows a training sign-in's password. User Administration shows a new API key once so it can be copied. Should UI-21 say "a secret is shown only where the member must copy it, once"? (reader 8)
31. **Subtitles that carry live facts.** **Ruled 12-10-26 (Doug): option A.** The facts move into the page body: a course's revision to the foot of the course; System Settings' deployment line to a status row at the top of the Settings tab, amber when read-only. The fold stays "no subtitle, ever". The header folds away a page's subtitle (choice 13). On a course, the subtitle is its revision line. On System Settings, it is "This deployment: production · read-only (no database attached)". Should the fold spare a subtitle that a script fills, or should those facts move into the page body? (reader 8)
32. **Purpose lines on public forms (UI-7).** **Ruled 12-10-26 (Doug): option A.** A public form's one-sentence introduction is allowed, a named exception to UI-7; it still follows UI-27. Each public form has a one-sentence introduction under its title. Does it count as a purpose line? (reader 9)
33. **Wizard step buttons (UI-8).** **Ruled 12-10-26 (Doug): option A.** A wizard's Back, Next and Submit shown by step are outside UI-8, a named exception. The wizards hide Back, Next and Submit by step, and the survey hides Submit until the last section (your choice B, 11-13-26). Is step navigation outside UI-8? (reader 9)
34. **"Required" on public forms (UI-28).** **Ruled 12-10-26 (Doug): option A.** Public forms, survey questions and the password page say "Required" in words, like every staff form; the asterisk lines stand as failures. Should the public forms, survey questions and the password page say "Required" in words, instead of a red asterisk? (reader 9)
35. **The client's own read-only survey (UI-15, UI-24).** **Ruled 12-10-26 (Doug): option A.** The client's read-only survey uses UI-15's layout from the shared answer component; UI-15 is to cover it by name. UI-15 names staff pages. Should the client's own answers get the same treatment? (reader 9)
36. **Sponsor or Funder (UI-27).** **Ruled 12-10-26 (Doug): option B.** "Sponsor" on public pages, "Funder" in the staff tools, UI-27's one recorded exception to one name per thing. Staff tools say Funder, and the public page says "Become a Sponsor". Which name do the public pages use? (reader 9)
37. **Campaign names shown to the public.** **Ruled 12-10-26 (Doug): option A.** The "You arrived through …" campaign banner is removed from the public forms; the campaign is still recorded on the submission. A lead link's greeting by name is a separate feature and stays. The banner "You arrived through …" shows the campaign name as staff wrote it. Should the name be written for the public, or the banner dropped? (reader 9)
38. **Staff scripts on public pages.** **Ruled 12-10-26 (Doug): option A.** Public pages load only the pop-up script and their own form scripts; `core/branding.py` gains a staff-or-public check. This is the fix for Shared pieces 11 (F1). Should the public pages get only the pop-up, without the header, copy and format scripts? (reader 9)
39. **"Submit Application" (UI-27).** **Ruled 12-10-26 (Doug): option A.** "Submit Application" and the like stay. Doug's reason: "Those rules were for the application, not public facing forms that may have unique needs." Does "never Submit" cover a button that names its object, such as "Submit Application" and "Submit survey"? (reader 9)
40. **Sally Sponsor cannot use Funder Management on the Association's training system.** **Ruled 12-10-26 (Doug): option B.** Logged as `OPEN-ITEMS.md` #115; the funder record's Contributions and Grants tabs are audited when phase 6 converts Funder Management. On the local copy, signed in as Sally Sponsor, the Funder Management list says the session field definitions failed (HTTP 500), and every funder record is refused because her CRM role lacks read access to `CSponsorProfile`. This looks like a missing role grant on the Association's CRM, not a page fault. Should it be fixed there and the funder record audited again? (seen on screen, 12-10-26)
41. **Public pages follow only named rules.** Raised 12-10-26 from Doug's reason on question 39. **Ruled 12-10-26 (Doug): option A.** `UI-STANDARDS.md` gains a short "Public pages" section: UI-1 to UI-36 govern the applications, and public pages follow only UI-3, UI-13, UI-27 (except where ruled), UI-29, UI-34 and UI-35, plus the public rulings of questions 5, 28, 32 to 35, 37 and 38. The public lines this covered are struck above; lines on messages that do not name their fields, the delivery failure with no reference, and the client's read-only survey stand.
42. **The sign-in box's Show button and the Tab order (UI-34).** **Ruled 12-11-26 (Doug): option B.** Tab reaches Show; this reverses the 10-11-26 ruling. Built in v0.434.3. UI-34 says every action can be reached without a mouse; Doug ruled on 10-11-26 that Tab skips Show, so Tab goes Username, Password, Sign in. Keep the 10-11-26 ruling as a recorded exception to UI-34, or let Tab reach Show?

## Phase 6, first build: the shared pieces

Built as one piece (Doug, 12-10-26), v0.434.0 to v0.434.2, on branch `ui-phase6`, not pushed.

- **v0.434.0** fixed Shared pieces 1 to 4, 9 to 17, 17a, 22 to 24, 31 to 34, 37, 72 and the Company pilot's three faults, and made public pages take none of the UI switches (question 41). Shared pieces 19 was held by Doug's 10-11-26 ruling (question 42).
- **v0.434.1** added **Close this tab** to the sign-in guard's cover (Doug, 12-11-26, option A).
- **v0.434.2** kept the cover's three buttons on one row (Doug, 12-11-26).

**Checked 12-11-26, all passed:**
- by Claude on screen, as the administrator: the bridge in Client Administration and on My Email; Back; Help, About and the report form; the Company pilot's address, width, Edit and Escape; the grid footer's buttons; the menu's focus ring; My Settings from the home page; the public form's column and F1
- by Doug, with the runbook https://claude.ai/artifact/DPcGBaFbCRCkCMnSLBrraY: System Settings' countdown in one pop-up and It works — keep it; the sign-in warning's Sign in anyway and Cancel in the pop-up; Help's Send showing Sent ✓; and Close this tab

Not yet checked: Event Administration's Website preview and Email templates, switched off on the local copy; they wait for the Association.

## Phase 6, second build: Client, Partner and Funder Management

Built 12-11-26 as v0.435.0 behind `UI_SESSIONS`, then corrected through v0.435.4 after Doug found four faults in minutes and the screen check that followed found more. Not pushed.

**Checked on screen 12-11-26 and passing:**
- as the administrator: Partner Management's list, Add a partner, a record's Details page and its Edit pop-up, the company pop-up, the Sessions, Referred Clients and Documents tabs; Funder Management's record, Contributions and New contribution; Client Administration's engagement pop-up, Available Mentors, and Mentor detail now shown alone (Available Mentors returns when it closes); the Workspace Directories' View and Edit pop-up; Analytics' metric editor and Marketing Management's New campaign at about 90% of the window; Chapter News' editor
- as Joe Mentor: Client Management's list and record, its tab order, title and Close, the notes view and the notes Edit pop-up with its rich text menus, the record's Edit pop-up, Send evaluation, the composer, the session editor as a pop-up with its time grid and Escape, Cancel back to the record, and the session read view's Back and phones

**Owed:** designed View screens for the other record types (UI-25; Contacts and Companies done 12-11-26, the mentor profile 12-13-26 in Mentor Administration and Client Administration's pop-up); ~~the shared search, filters and count (UI-31) on the other applications' lists~~ done: Client, Partner and Funder Management, the Workspace Directories, Client Administration's lists, Mentor Administration's roster and Submission Admin 12-12-26; Analytics' Manage view, My Email and Marketing Management's main lists 12-13-26 (v0.456.0 to v0.459.0; tables inside Marketing's pop-ups await a ruling, `OPEN-ITEMS.md` #114); the applications switched off on the local copy (Event Administration, My Email, Submission Admin's correspondence, Server Administration) and the Training center's pop-ups are not checked. ~~A record page sometimes takes 15 to 20 seconds to appear after a reload.~~ Closed 12-11-26 as not reproduced (Doug, option A): as Joe Mentor, three client records showed their Overview in 1.4 to 1.7 seconds, and a forced reload in 1.7 (the record read 0.7 seconds, 15 CRM calls side by side). The slow loads were seen only in Claude's automated browser tab, which slows pages not in front; inferred, not proven. Partner and Funder records were not measured as the administrator.

## Phase 6, third build: the date-only control

Built 12-11-26 as v0.436.0 behind `UI_GRIDS` (`frontend/shared/datefield.js`, `datefield.css`). Every date-only box on a staff or mentor page shows the date as the member reads it and opens one calendar; the page's own date input stays hidden and keeps the value. Not pushed.

**Checked on screen 12-11-26 as the administrator, with the script loaded into each page before the local copy's restart:** the Activity page's four dates; Partner Management's Edit partner pop-up (three dates named by their labels, a typed 1/5/27 read as Jan 5, 2027, "banana" marked with a message, Escape closing only the calendar); the New session pop-up's Start date beside the time; Analytics' custom range; Mentor Administration's Compliance tab showing its stored dates. Doug restarted the local copy and ran the runbook (https://claude.ai/artifact/AjifwJsvYiWuDK48koa5U1) 12-11-26: done, no difference reported. The local copy then served v0.436.1.

## Phase 6, fourth build: contact rows in pop-ups

Built 12-11-26 as v0.437.0 behind `UI_SESSIONS`: a contact row's Edit opens a pop-up, Make primary and Remove sit in Other Actions ▾ and ask first, + Add's choices open in pop-ups, and no row button is greyed out. Checked on screen by Claude as the administrator (Partner Management) and as Joe Mentor (Client Management); Doug's runbook (https://claude.ai/artifact/Pm95LET4BaoBKFuPsM9y3S) done 12-11-26, no difference reported. Pushed 12-11-26; the Association and production read v0.437.0 at 19:00. Not checked: Make primary, Funder Management, and an action that writes to the CRM.

## Phase 6, fifth build: More ▾ and the designed View screens

- **More ▾** (v0.438.0, v0.438.1, behind `UI_SESSIONS`): only tabs that would wrap go under More ▾ (Doug, 12-11-26, option B). Checked by Claude as Joe Mentor; pushed 12-11-26.
- **The Contact View screen** (v0.439.0 to v0.439.2, behind `UI_PILOT`): approved by Doug 12-11-26; checked by Claude as the administrator on Nora Ashworth; pushed. Two test values saved during the runbooks (Nora's preferred name, Sable Point's start date) were cleared through the application; Enter in a date box no longer saves a pop-up.
- **The Company View screen's remaining fields** (v0.440.0, v0.440.1, behind `UI_PILOT`): approved by Doug 12-11-26; role groups show only for that role. Checked by Claude on Maple Ridge Enterprise Center and by Doug on the Association (Blue Heron Foundation: As a partner gone) 12-11-26. The field check passes for both screens on the Association's CRM.

## Phase 6, sixth build: the record lists' search and filters

v0.441.0, behind `UI_SESSIONS`: Client, Partner and Funder Management's record lists follow UI-31 (filters first, a several-choice Status, chips, a forgiving search over every column shown with highlighting, a named count, the member's memory, UI-29's empty message), through list pieces added to the shared grid. Checked by Claude as the administrator (Partner, Funder) and as Joe Mentor (Client) 12-11-26; Doug's runbook (https://claude.ai/artifact/RY4CoJQ975D8362kJ5Mdpy) done 12-12-26, no difference reported. Not checked: the Mail drop-down (no unread mail on the local copy).

## Phase 6, seventh build: the Workspace Directories' search and filters

v0.442.0, behind `UI_GRIDS`: the Companies, Contacts, Mentors and Partners grids follow UI-31 (a server search word by word over every column shown, highlighted, with Clear; chips with Clear filters; "12 of 184 companies"; the member's filter memory; UI-29's empty message). Each filter keeps one choice; the grids still load a page at a time (UI-22, owed). Checked by Claude as Joe Mentor on all four grids 12-12-26; Doug's runbook (https://claude.ai/artifact/W3cVrpiLhpsi7X4ct7RzEe) done 12-12-26, no difference reported.

## Phase 6, eighth build: Client and Mentor Administration's lists

v0.443.0, behind `UI_GRIDS`: Client Administration's engagement list (forgiving search with highlighting and Clear, status chips with Clear filters, "5 of 19 engagements" against every engagement, the member's statuses remembered, the action-needed statuses on a first visit, UI-29) and Mentor Administration's roster (filters first, the same search, chips, count, memory and UI-29). Checked by Claude as the administrator 12-12-26; Doug's runbook (https://claude.ai/artifact/VBvizyKEwDKhfu96KvjZd2) done 12-12-26, no difference reported. Not yet: the Available Mentors list inside Client Administration.

## Phase 6, ninth build: Available Mentors

v0.443.1, behind `UI_GRIDS`: Client Administration's Available Mentors list follows UI-31 (filters first, Capacity as a drop-down, chips with Clear filters, a forgiving search over every column shown with highlighting and Clear, "19 of 26 mentors", the member's filters remembered with Status: Active on a first visit, UI-29). Checked by Claude as the administrator from Review Mentors 12-12-26; Doug's runbook (https://claude.ai/artifact/1fF94DjsofFA54yn9yq21F) done 12-12-26, no difference reported; pushed. Not checked: the list opened from an engagement's Assign or Reassign. Client Administration's lists are all converted.

## Phase 6, tenth build: Submission Admin's lists

v0.446.0, behind `UI_GRIDS` (numbered after the Training center's v0.444.0 and v0.445.0, which reached main first): the queue follows UI-31 (filters first, the search moved into the toolbar with Clear, forgiving and highlighted, filter chips with Clear filters, "12 of 40 submissions", the member's filters remembered with Response: open on a first visit, UI-29); the count chips stay as a grey summary (Doug, 12-12-26, option A); Other correspondence gains a search and a count. Checked by Claude on the local copy with made-up rows in the page only; Doug's runbook on the Association with real submissions (https://claude.ai/artifact/EfWUMVJw5pUSPG6qsRJFqW) passed 12-12-26.

## Phase 10, track B: colours, buttons, markers and filters

Built 12-12-26 by `prds/ui-standards-build-plan.md` phase 10 and `prds/ui-grid-fit-and-buttons-plan.md` § 3: every shared colour a token (v0.448.0); one button size and three colours, no red button, six deletes made to ask first (v0.450.0); markers as coloured words, clickable chips as buttons, attachments with Remove (v0.451.0); filters without chips, marked in place, "filtered" in the count, one Clear filters button (v0.453.0, which also shipped Event Administration's lists). Stops B1, B2 and B3 passed by Doug 12-12-26 on the local copy, and on the Association for Submission Admin and Event Administration (https://claude.ai/artifact/3daeeHCiBKLRrPZF4PXCXA). This supersedes the filter chips recorded in the fifth to tenth builds above.

## Changes owed from the rulings

Every question above was ruled by Doug on 12-10-26. These document changes follow from the rulings and are not yet made. Each goes through its own file's rules: a revision and a change-log row, and for `prds/prospect-marketing/rulings.md` an appended ruling, with one session on that arc at a time.

- `UI-STANDARDS.md` (done 12-10-26, revision 0.26):
  - UI-4: the reading-width sentence (question 4), and public forms' 750-pixel column (5)
  - UI-7: the public form introduction (32)
  - UI-8: switched-off features and CRM fields left out by design (2), menus with no permitted item (3), a wizard's step buttons (33)
  - UI-10: settings pages keep their forms (10), dry-run controls outside the standard (27)
  - UI-15: the client's read-only survey (35)
  - UI-17: every setup, administrators' included (17)
  - UI-18: the birthday greeting (12), the copied Sign Up pop-up (23), public pages show problems on the page (28)
  - UI-21: a secret shown once to be copied (30)
  - UI-24: labels at 13 pixels (6)
  - UI-27: setting keys on System Settings (22), Sponsor on public pages and Funder inside (36)
  - UI-31: a grid defined as a table of records that can be sorted (17)
  - a new "Public pages" section (41)
- `prds/ui-standards-build-choices.md`: choice 5's title corrected to "Message" (1). Done, revision 0.8.
- `prds/prospect-marketing/rulings.md`: a ruling appended that overturns the tab part of ruling 130 (7).
- `campaigns/CLAUDE.md`: Review's row entry recorded as an exception to UI-10 (9).
- `sessions/CLAUDE.md`: no exception for the notes double-click (13); nothing to add.
- Root `CLAUDE.md`: the My Mentor Profile line "Keep the marked block in styles.css in sync" removed when the copied preview goes (15). Not yet: the copy still exists, so the line stays until phase 6 removes it.
- `OPEN-ITEMS.md`: #115 added (40); done.

## Not checked

- The code half was read from the code only. Colours, contrast, real button heights, focus rings and tab order come from the CSS, not the screen. The rendered half checks them.
- The readers could not tell which switches are on locally (there is no `.env` in the worktree). Reader 1 audited the new home page and added a short section for the old one.
- `sessions/frontend/app.js` (8,635 lines) was read by section and searched by pattern. Some of its line references are approximate, to within a few lines.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.36 | 12-13-26 15:10 | Claude (Claude Code) | Owed line: the mentor profile's View screen built. |
| 0.35 | 12-13-26 11:20 | Claude (Claude Code) | Owed line: UI-31 finished on Analytics, My Email and Marketing Management. |
| 0.34 | 12-13-26 00:03 | Claude (Claude Code) | New section: phase 10, track B, built and checked. |
| 0.33 | 12-12-26 13:11 | Claude (Claude Code) | New section: phase 6's tenth build, Submission Admin's lists (v0.446.0), checked and pushed. |
| 0.32 | 12-12-26 01:42 | Claude (Claude Code) | New section: phase 6's ninth build, Available Mentors (v0.443.1), checked and pushed. |
| 0.31 | 12-12-26 00:58 | Claude (Claude Code) | New section: phase 6's eighth build, Client and Mentor Administration's lists (v0.443.0), checked and pushed. |
| 0.30 | 12-12-26 00:24 | Claude (Claude Code) | New section: phase 6's seventh build, the Workspace Directories' search and filters (v0.442.0), checked and pushed. |
| 0.29 | 12-12-26 00:04 | Claude (Claude Code) | New section: phase 6's sixth build, the record lists' search and filters (v0.441.0), checked and pushed. |
| 0.28 | 12-11-26 23:36 | Claude (Claude Code) | New section: phase 6's fifth build, More ▾ and the Contact and Company View screens, checked and pushed. |
| 0.27 | 12-11-26 19:58 | Claude (Claude Code) | The slow record page closed as not reproduced (Doug, option A), with the measurements. |
| 0.26 | 12-11-26 19:00 | Claude (Claude Code) | New section: phase 6's fourth build, contact rows in pop-ups (v0.437.0), checked and pushed. |
| 0.25 | 12-11-26 15:56 | Claude (Claude Code) | Question 8 overturned for every record page (Doug, 12-11-26, option A). |
| 0.24 | 12-11-26 15:31 | Claude (Claude Code) | The third build's runbook done by Doug, no difference reported. |
| 0.23 | 12-11-26 15:16 | Claude (Claude Code) | Question 8 overturned for Client, Partner and Funder Management (Doug, 12-11-26, option A): Overview returns as the first tab (v0.436.1). |
| 0.22 | 12-11-26 15:05 | Claude (Claude Code) | New section: phase 6's third build, the date-only control (v0.436.0), and what was checked on screen. Removed from the second build's owed list. |
| 0.21 | 12-11-26 14:11 | Claude (Claude Code) | New section: phase 6's second build, Client, Partner and Funder Management (v0.435.0 to v0.435.4), what was checked on screen, and what is owed. |
| 0.20 | 12-11-26 00:58 | Claude (Claude Code) | New section: phase 6's first build, the shared pieces (v0.434.0 to v0.434.2), checked and passed 12-11-26 by Claude and by Doug's runbook. Question 42 added 12-11-26. |
| 0.19 | 12-10-26 23:33 | Claude (Claude Code) | Question 40 ruled (option B, `OPEN-ITEMS.md` #115); every question now ruled. New section "Changes owed from the rulings". |
| 0.18 | 12-10-26 23:27 | Claude (Claude Code) | Question 41 added and ruled (Doug, 12-10-26, option A): public pages follow only the rules their own section names. 18 public-page lines struck. |
| 0.17 | 12-10-26 23:25 | Claude (Claude Code) | Doug's rulings on questions 34 to 39 (12-10-26): "Required" in words everywhere; the client's survey uses UI-15; Sponsor on public pages, Funder inside; the campaign banner goes; public pages load only the pop-up; "Submit Application" stays, because the rules were written for the application, not public forms. |
| 0.16 | 12-10-26 23:13 | Claude (Claude Code) | Doug's rulings on questions 30 to 33 (12-10-26): a secret may be shown once to copy; live facts move out of subtitles; public forms keep a one-sentence introduction; a wizard's step buttons are outside UI-8. |
| 0.15 | 12-10-26 23:10 | Claude (Claude Code) | Doug's rulings on questions 25 to 29 (12-10-26): Location stays free text; the presenting invitation is rewritten; dry-run controls are outside the standard; public pages show problems on the page; a note under a field while typing is allowed. |
| 0.14 | 12-10-26 22:52 | Claude (Claude Code) | Doug's rulings on questions 21 to 24 (12-10-26): Analytics drops the page Subtitle; System Settings keeps setting keys, Analytics drops its Key column; the copied Sign Up pop-up keeps the site's look; a registration swaps the form for the confirmation. |
| 0.13 | 12-10-26 22:38 | Claude (Claude Code) | Doug's rulings on questions 16 to 20 (12-10-26): instructions move under their field; every setup is a wizard and UI-31 covers grids only; the mentor page keeps its look but follows UI-25; a Contact's Events tab follows Communications; the activity page has one set of dates. |
| 0.12 | 12-10-26 22:29 | Claude (Claude Code) | Doug's rulings on questions 11 to 15 (12-10-26): Send shows "Sent ✓"; the birthday greeting is outside UI-18; a notes double-click copies; Cancel in Sign in again stays on the page; the copied website preview goes. |
| 0.11 | 12-10-26 22:23 | Claude (Claude Code) | Doug's rulings on questions 6 to 10 (12-10-26): 13 pixels is the floor for labels; only engagement records open in their own tab; the View screen takes in the Overview; Submission Admin confirms in a pop-up while Review keeps row entry; a settings page keeps its forms. |
| 0.10 | 12-10-26 22:10 | Claude (Claude Code) | Doug\'s rulings on questions 1 to 5 (12-10-26): the bridge keeps "Message"; switched-off features and empty menus are left out by design; prose may keep a reading width; public forms keep a 750-pixel column. 20 lines struck or restated. |
| 0.9 | 12-10-26 21:47 | Claude (Claude Code) | Rendered half, signed out: the five public forms opened (not submitted), F1 on a public form, the survey error page; the newsletter, webinars and password pages are switched off locally and answer raw JSON. |
| 0.8 | 12-10-26 21:45 | Claude (Claude Code) | Rendered half, sign-in 7 (Admin): System Settings (Settings, the Change setting pop-up, Feature readiness, Environment diff, Operations, History), User Administration (the list, an account, Permissions, Account health; Logins and their Contacts off), Analytics with Manage, Chapter News (empty). Event Administration, Server Administration and the Integrations tab are switched off on the local copy. |
| 0.7 | 12-10-26 21:36 | Claude (Claude Code) | Rendered half, sign-in 6 (Mark Marketing): Submission Admin (empty queue), the Email templates editor (new section, not in the code half), Marketing Management\'s Leads, Campaigns, Lists, Review, Calls and Imports tabs, and the home page\'s Analytics panel. |
| 0.6 | 12-10-26 19:18 | Claude (Claude Code) | Rendered half, sign-in 5 (Sally Sponsor): Funder Management list only; every funder record refused for a missing CRM read grant, so the record, Contributions and Grants are not checked. Question 40 added. |
| 0.5 | 12-10-26 19:08 | Claude (Claude Code) | Rendered half, sign-in 4 (Partner Manager): Partner Management — the list, the Add a partner pop-up, and a partner record with its Overview, Referred Clients, Campaigns and History tabs. 10 lines confirmed, 5 added. |
| 0.4 | 12-10-26 19:02 | Claude (Claude Code) | Rendered half, sign-in 3 (Mentor Admin): Mentor Administration — the roster at three widths, a mentor record and its Compliance and Status tabs — and Analytics as Mentor Admin sees it. 14 lines confirmed, 1 struck (the 1,480-pixel cap), 6 added. |
| 0.3 | 12-10-26 18:59 | Claude (Claude Code) | Rendered half, sign-in 2 (Kitty Cat): Client Administration — the list, the engagement pop-up and its tabs, Available Mentors and Mentor detail, at full width, 1,000 and 700 pixels. 19 lines confirmed, 6 added. |
| 0.2 | 12-10-26 18:23 | Claude (Claude Code) | Rendered half, sign-in 1 (Joe Mentor): the home page and Help, Client Management, My Mentor Profile, Ambassador Activity, the Workspace Directories (grids, the Company pilot, a Contact, a Mentor), My Email, the Training center and My settings. 57 lines confirmed, 3 struck, 42 added; Shared pieces 17a added (Back names the last application visited). |
| 0.1 | 12-10-26 18:12 | Claude (Claude Code) | Code half: the nine readers' files merged into one, with Shared pieces de-duplicated and the questions merged. `prds/ui-audit/` removed. |
