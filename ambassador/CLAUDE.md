# ambassador/ — the Ambassador Program

Last Updated: 12-24-26 11:07 · Revision 1.6

Members log how they spread the word; each report is recorded on the right
partner, funder or client, and referrals are credited. Decisions AM1 to AM7
(Doug, 11-21-26): `prds/Ambassador Program/ambassador-program-decisions.md`.
Build document: `prds/Ambassador Program/ambassador-program-prd.md`. Dark
behind `AMBASSADOR_PROGRAM`; what is owed is in `OPEN-ITEMS.md` #91.
Claude Code loads this file only when a session works in this folder.

## The pieces

- `frontend/index.html` + `app.js` — `/ambassador/`, the member's page: the
  shared sign-in box (`frontend/shared/signin.js`) when signed out, the form,
  the thank-you, My activity with Correct.
- `frontend/review/` — `/ambassador/review/`, the program team's list.
- `router.py` — `/ambassador/api/…`. Mentor routes gated by
  `AMBASSADOR_ALLOWED_TEAMS`, review routes by `AMBASSADOR_REVIEW_TEAMS`
  (plus Mentor Administration for the read-only tab's route).
- `lookup.py` — the form's fill-in, read **as the mentor**.
- `store.py` + migration 0053 — `ambassador_report`, written before any CRM call.
- `runner.py` — the web's one try and the worker's retries (backoff 1 minute
  to 6 hours, then failed); `delivery.py` — the chain, under the org-wide
  key through `ResumableClient`.
- `referrals.py` — new referred people, and the credit at application
  (called by the client, partner and funder form deliveries).
- `service.py` — My activity, corrections, the review list and its actions.
- `platforms.py` — the social media platforms of a post report and the
  ZIP code of every other report (rulings AP1 to AP8, Doug 12-13-26): the
  one metadata read that finds their fields (`detect`), and their checks.
- `forms.py` — the forms of an event and of a success story (topic 172
  item 3): which questions this CRM can keep, their checks, what goes in the
  note instead, and whether a story may be shared.
- `notify.py` + `email.py` — every email, from `OPS_MAILBOX`, wording
  versioned `ambassador.v1`.
- `analytics/ambassador.py` — the Ambassador Program analytics page, for
  the teams that open Analytics. **The program team no longer opens
  Analytics for it** (Doug's ruling 12-13-26, option C): it reads the same
  page as *Program figures* in the review list (below).
- `frontend/review/figures.html` — *Program figures* (#124, task 6).

## Rules kept here

- **Never tell a mentor who is a client** (AM3 item 3). The thank-you is the
  same for every outcome; the lookups return only Contact and Company fields;
  My activity reads `MINE_SELECT`, which leaves out `matchStatus` and
  `routedTo`; the Mentor Role's field rules hide them in the CRM too
  (`scripts/migrate_ambassador_roles.py`).
- **A report belongs to the sign-in**: the mentor's profile is resolved on
  the server (`sessions.service.resolve_manager_profile`), never sent by the
  browser.
- **A mentor's report never overwrites curated CRM data**: corrections stay
  on the activity; Referred by fills only when empty; the marketing opt-in
  is set true only.
- **"Ambassador Contact" sessions are never mentoring.**
  `core/session_kinds.py` is the one rule; `tests/test_ambassador.py` fails
  when a module reads `CSession` without it or an exemption with a reason.
- **The action log points at the mentor's profile** and names the activity
  in its details: `CActionLog.record` cannot name a `CAmbassadorActivity`.
- **A referred funder starts Prospective** (the existing funder status for
  "being approached"); a referred partner starts Candidate, as the partner
  form's own inbound value.
- **The partner and funder forms reuse a referred profile only when** it is
  on the same company, has Referred by, has no manager and still has its
  starting status (`referrals.referred_candidate`).
- **No possessive of the organization's name** in any wording.
- **The review list writes under the org-wide key, read back**
  (`service.write_checked`, v0.360.2). Staff are usually in the Mentor Team
  too, and the Mentor Role's field rules then drop the follow-up and review
  fields with an HTTP 200 (found on the Association 11-21-26). Never move
  those writes back to the staff member's own sign-in.

- **Platforms and the ZIP code are dark until the CRM has their fields**
  (`socialPlatforms`, `socialPlatformOther`, `zipCode`; handoff § 5).
  `platforms.detect` is the one place that decides; the session, the
  checks, the delivery, the selects and the correction all take its answer,
  and a field the CRM lacks is never named in a `select` or a write. A save
  reads it `strict`, so a failed metadata read is retried, never taken as
  "no such field". The tick boxes are the CRM's own options: never write a
  platform's name into the page or the code. An option the CRM does not
  know is dropped before the write (the CRM refuses an unknown multi-value
  option outright), and a post report still needs one it knows.
- **A member's correction of the platforms or the ZIP code is read back**
  (`service.PlatformsDropped`): the member's own role writes it, and a
  field rule would drop it with an HTTP 200. The three fields carry no
  field rule on the Mentor Role (`MENTOR_EDITABLE` in the roles script).
- **The ZIP code null-fills a postal code, never overwrites one**
  (`delivery.fill_postal`): the Contact's `addressPostalCode` and the
  Company's `billingAddressPostalCode`, on a record the report created or
  matched, under the org-wide key, best-effort, noted in `routedTo`. The
  ZIP code of an event (*Represented us at an event*) is never copied, and
  a member's later correction of the ZIP code stays on the activity.

- **An event's and a story's five fields are dark one by one**
  (`eventName`, `eventHost`, `peopleReached`, `storyText`, `storyConsent`;
  handoff § 6): `platforms.detect` finds them in the same one read, and a
  Read-only or differently typed field counts as absent. While the event's
  name or the story's text has no field, the note asks for it.
- **An answer is never dropped in silence.** The captured report keeps what
  was typed; `forms.split` puts in the note, in words, what the CRM cannot
  keep; a too-long text is refused, never cut. Where only a note is shown (an
  email, a session), use `forms.with_note`, never `note` alone.
- **The sharing question is required on a new story** (Doug, 12-24-26,
  172.5; `forms.REQUIRED`). A story saved without an answer may stay without.
- **Only "Yes" is an agreement to share a story** (`forms.agreed`). A new
  screen that shows a story shows its words too.
- **A success story leaves the review list only by Seen**, whatever happened
  to its person (`service.OPEN_STORIES`, the one condition: the list, the home
  page's *Success stories to read* row and its dismissal read it). The
  delivery never marks one Seen, and a member's correction of a seen story
  brings it back (`service.reopen_story`).
- **An event's Zipcode is never a person's**: the one box moves between the
  two forms and is emptied as it moves.

- **My activity and the review list are on the grid standard**
  (`UI-STANDARDS.md` UI-31; neither has a filter): the shared toolbar gives
  the count, the search and Options ▾, and the review list's Refresh is
  among its actions. Neither page writes a count, an empty line or a
  drop-down of its own; the empty words are the toolbar's `empty`. Tests:
  `tests/test_grid_nofilter.py`; local copy:
  `scripts/dev/grid_nofilter_preview.py`.

## Program figures (#124, task 6)

The Analytics Ambassador Program page drawn inside Ambassador Review (Doug's
rulings AA2 and AA4, 12-19-26; `prds/124-analytics-access-plan.md`), behind
`HOSTED_FIGURES` and `AMBASSADOR_PROGRAM`. The server decides everything
shown: `analytics/hosts.py`, host `ambassador-review`, gated by
`AMBASSADOR_REVIEW_TEAMS`, never the Analytics view team. Never add a second
way to these figures here.

- **The button**, *Program figures*, is one of the review list toolbar's page
  actions (`#reviewActions`), beside Refresh and in its look. `/session`
  sends `hostedFigures`; the button is left out while it is false (UI-8's
  switched-off exception).
- **The page** is `frontend/review/figures.html`, in the same tab:
  `CBMHostedPage.mount(el, {host: "ambassador-review", page: "ambassador"})`
  (`frontend/shared/hosted-page.js`) draws the date range, Refresh, the eleven
  panels, drill-downs and downloads. It writes no figure of its own.
- **A drill-down on these eleven figures lists no records**: each is
  calculated in code (no builder definition), so the pop-up says so
  (`analytics/drill.py`, `CANNOT_NAME`), as it does in Analytics. A panel's
  Export to Excel still downloads its figures.
- **Back**, "← Back to the review list", uses the browser's Back where the
  list opened the page, else opens the list. The list's sort and widths are
  the toolbar's own memory; its search and scroll are kept in
  `sessionStorage` (`ambassador.reviewReturn`) for the one return
  (`openFigures` / `restoreList` in `review.js`).
- Local copy: `scripts/dev/hosted_ambassador_preview.py`. Tests:
  `tests/test_hosted_ambassador.py`.

Tests: `tests/test_ambassador.py`, `tests/test_ambassador_platforms.py`,
`tests/test_ambassador_forms.py`, `tests/test_ambassador_forms_browser.py`;
fakes in `tests/ambassador_fakes.py`. A local copy of the activity page
with canned data: `scripts/dev/ambassador_preview.py`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.6 | 12-24-26 11:07 | Claude (Claude Code, helper 172-ambassador-forms) | The forms of an event and of a success story: `forms.py`, the rules on their answers, the agreement to share and the review list (topic 172 item 3). |
| 1.5 | 12-19-26 11:04 | Claude (Claude Code, helper 124-ambassador-figures) | Program figures: the Ambassador Program page in Ambassador Review (#124, task 6). |
| 1.4 | 12-14-26 18:47 | Claude (Claude Code) | My activity and the review list on the grid standard (UI-31, #129). |
| 1.3 | 12-13-26 23:05 | Claude (Claude Code) | The social media platforms and the ZIP code (Doug's rulings AP1 to AP8, 12-13-26): `platforms.py`, the dark-until-built rule, the read-back of a member's correction, and the postal code null-fill. |
| 1.2 | 12-13-26 21:14 | Claude (Claude Code) | The program team no longer opens Analytics for the Ambassador Program page (Doug's ruling of 12-13-26 (option C)). |
| 1.1 | 11-21-26 11:47 | Claude (Claude Code) | The review list writes under the key (v0.360.2). |
| 1.0 | 11-21-26 03:01 | Claude (Claude Code) | Created with the build (v0.360.0). |
