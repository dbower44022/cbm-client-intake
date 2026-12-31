# ops/ — Submission Admin

Last Updated: 12-31-26 14:27 · Revision 1.6

Detail for Submission Admin (`/ops`): the two status axes, coordination, held rows, close and discard, thread-anchored email, the info@ capture.

Claude Code loads this file only when a session reads or edits files in this
folder. The rules other packages depend on stay in the root `CLAUDE.md`, which
also points here. Moved word for word from the root file on 10-30-26, when
it passed its 80,000-character limit; edit it here from now on.

## Submission Admin — `/ops`

Marketing Admin Team. A multi-admin review-and-respond workspace over the
durable store. Staff reference: `submission-admin.md`.

- **Two status axes, deliberately separate**: **Intake status** (what happened
  to this arrival — Received / Completed / Held-Spam / Held-Email / Error /
  Discarded, the CRM receipt vocabulary) and **Response status** (where the
  reply conversation stands — New → In progress → Reply owed / Waiting on them →
  Responded → Closed). Machine words like `pending`/`needs_attention` never
  render, in a filter's choices as anywhere else.
- **The queue and Other correspondence are on the one grid toolbar**
  (`UI-STANDARDS.md` UI-31, `prds/grid-standard-plan.md`; 12-14-26). The
  queue declares three tick-box filters, `QUEUE_FILTERS` in
  `ops/frontend/app.js`: Intake status, Response status and Form, applied in
  the browser over the whole loaded queue. **It opens on every response
  status but Closed** (`OPEN_RESPONSES`, a starting view, ruling GS5): Clear
  returns there, and Show everything in the panel reaches the closed rows.
  The "—" of an arrival with no conversation is the choice *No conversation*.
  **There is no strip of counts** (ruling GS8); never bring one back. Other
  correspondence has no filter: its toolbar gives the count, the search and
  Options ▾. The page writes no filter control, count or search of its own.
- **No owner — coordination by visibility**: an attributed comment stream, an
  automatic activity feed, and presence ("viewed 4 min ago").
- **A Held-Company row has its own control, not Approve** (v0.238.0): the
  company the submission names exists at a different web address, so
  *Company ▾* offers *Same company* / *Different company* (name required,
  must differ from the one on file); both write `delivery_overrides` and
  re-queue. A bare re-drive is not offered — it would hit the same conflict.
- **A held volunteer application has its own control too** (v0.401.0,
  `VOLUNTEER_PROFILE_HOLD`, status `held_mentor`, shown as Held-Duplicate):
  its sender already has a mentor profile, so *Profile ▾* offers *Make a
  second profile anyway*, which writes the override
  `allow_second_mentor_profile` and re-queues; the same person is Discard.
  **Only a BMA-email match may take a second profile** (Doug, 12-07-26,
  option B, v0.402.1): a Contact match would reuse the Contact and take its
  link from the first profile, so the endpoint refuses it (409) and the
  delivery holds it again even with the override.
- **Add mentoring to the existing profile** (#130, rulings MR7 and D2;
  behind `MEMBER_REGISTRATION`): *Profile ▾* offers it first on a held
  volunteer application whose existing profile is typed Member. The server
  marks the row (`canAddMentoring`, the type read live); the page never
  decides. The pop-up reads `GET …/add-mentoring`, which names every answer
  that would be left out, in the form's own labels. The press writes the
  override `add_mentoring_to_profile` (the submission's id) and re-queues;
  delivery is `forms/volunteer/orchestrator._add_mentoring`: empty fields
  only, no second profile or Contact, the type and status never written, the
  applied-to-mentor record saved. **An answer already on file is never
  replaced or added to**, with one exception (Doug, ruling 130.10,
  12-31-26): a Yes to the felony question goes over a stored No, never the
  reverse (`_PROFILE_TRUE_WINS`), and the action history records it with its
  old and new values. What is left out (`notAdded`) and what went over a No
  (`replaced`) are on the result, the pop-up and the Details tab. A member who came by `/member/` always has text in
  `mentoringWhyInterested`, so their new "why" is always left out.
  Local copy: `scripts/dev/add_mentoring_preview.py`. Tests:
  `tests/test_volunteer_add_mentoring.py`.
- Both holds raise `core.crm_upsert.HoldForReview`, which the worker and the
  immediate delivery store under the exception's `status`.
- **Close requires a reason**; discard requires one too (422 without) and stamps
  who/when/why on the CRM receipt. A submitter replying on an anchored thread
  after close **auto-reopens** it.
- **Record-creating submissions auto-close** on successful delivery ("Process
  completed") — they are owned by the downstream admin team from that point, so
  the open queue is only info-request and info-email items needing a reply.
- **Email is thread-anchored**, not an address search: every send records its
  Gmail thread on the submission, and the conversation view reads only anchored
  threads. Sends go as **`OPS_MAILBOX`** (info@, display name "CBM Info") so
  every admin sees the same conversation.
- **Inbound info@ capture**: the worker polls the shared inbox and captures each
  new thread as a **held `info-email` submission** for triage. Approve = redrive
  (creates CRM records via the info-request orchestrator); Discard = spam with
  zero CRM residue. Layered stateless dedup means replies to anchored threads
  never double-capture. **Only ONE poller may run** — setting `OPS_MAILBOX` on
  both environments double-captures.
- **Other correspondence** surfaces inbound info@ threads not tied to a
  submission (replies to notices staff sent), read and replied to in-app,
  nothing stored.
- `?submission=<id>` deep-links a row even when filtered out; alert emails use
  it via `APP_BASE_URL`.

## Feedback figures (#124, task 5)

The Analytics Feedback page drawn inside Submission Admin (Doug's rulings AA2, AA4 and AA7, 12-19-26; `prds/124-analytics-access-plan.md`), behind `HOSTED_FIGURES` and feedback surveys. The server decides everything shown: `analytics/hosts.py`, host `ops`, gated by `OPS_ALLOWED_TEAMS`, never the Analytics view team. Never add a second way to these figures here.

- **The button**, *Feedback figures*, is one of the queue toolbar's page actions (`#queueActions`). `/session` sends `hostedFigures`, true only while `HOSTED_FIGURES` and feedback surveys are both on; the button is left out otherwise (UI-8's switched-off exception).
- **The page** is `frontend/figures.html`, in the same tab: `CBMHostedPage.mount(el, {host: "ops", page: "feedback"})` (`frontend/shared/hosted-page.js`) draws the date range, Refresh, the panels, drill-downs and downloads. Seven panels: *By event* is there (AA7), *By mentor* is not (its Visible to). It writes no figure of its own.
- **Back**, "← Back to Submissions", uses the browser's Back where the queue opened the page, else opens the queue. The queue's filters and sort are the toolbar's own memory; its search and scroll are kept in `sessionStorage` (`ops.queueReturn`) for the one return (`openFigures` / `restoreQueue` in `app.js`).
- **Local copy:** `scripts/dev/hosted_ops_preview.py` (dry run, canned figures and submissions, signed in as a Marketing Admin Team member outside the Analytics team). Tests: `tests/test_hosted_ops.py`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.6 | 12-31-26 14:27 | Claude (Claude Code, helper 130-felony-yes) | Add mentoring: a Yes to the felony question goes over a stored No (ruling 130.10). |
| 1.5 | 12-22-26 09:47 | Claude (Claude Code, helper 130-add-mentoring) | Add mentoring to the existing profile (#130, task 3). |
| 1.4 | 12-19-26 11:05 | Claude (Claude Code, helper 124-ops-figures) | Feedback figures: the Feedback page in Submission Admin (#124, task 5). |
| 1.3 | 12-14-26 02:25 | Claude (Claude Code) | The queue and Other correspondence on the one grid toolbar; the count chips removed (grid standard, GS5 and GS8). |
| 1.2 | 12-07-26 01:35 | Claude (Claude Code) | Only a BMA-email match may take a second profile (v0.402.1). |
| 1.1 | 12-06-26 21:31 | Claude (Claude Code) | The held volunteer application and its Profile ▾ control (v0.401.0). |
| 1.0 | 10-30-26 01:09 | Claude (Claude Code) | Created from the root `CLAUDE.md` section, word for word (Doug's approval 10-30-26). |
