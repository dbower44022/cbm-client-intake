# Prompt — audit every page against the UI standards

Last Updated: 12-10-26 17:44 · Revision 0.1 — change log at the end.

Paste everything below the line into a new Claude Code session started in `~/work/ui-phase6`.

---

Operating mode: DETAIL.

**Goal.** Check every page and every pop-up of the cbm-client-intake applications, as rendered, against `UI-STANDARDS.md` (UI-1 to UI-36, revision 0.25 or later), and write each failure into `~/work/ui-phase6/prds/ui-standards-phase6-findings.md`. This is an audit: change no application code. The findings list is what phase 6 of `prds/ui-standards-build-plan.md` builds from, and what lets Doug review each screen once.

**Read first, in this order:**
1. `~/work/ui-phase6/UI-STANDARDS.md`, the whole file, with the Read tool.
2. `~/work/ui-phase6/prds/ui-standards-phase6-findings.md`: its rulings section binds you. My Mentor Profile's two colour-coded checkboxes stay as they are (Doug, 12-10-26); never list them.
3. `~/work/ui-phase6/prds/ui-standards-build-choices.md`: choices already made in Doug's place. A page following a choice is not a failure.
4. `~/work/ui-phase6/training/training-guide.md` § Sign-ins: which training sign-in reaches which application.

**What is already built, and must not be reported as missing per page.** Seven switches are on in the local copy: `UI_LOOK`, `UI_POPUPS`, `UI_HEADER`, `UI_GRIDS`, `UI_PILOT`, `UI_COURSES`, `UI_HELP`. The shared header, the menu, Help, Back to and Close, the shared pop-up, double-click copying, grid memory and the keyboard come from them. Report a failure of one of those shared pieces once, under "Shared pieces", not on every page. The designed View screen and Edit pop-up exist only on the Workspace Directories' Company record (the pilot).

**How to see the pages.** A local copy runs at `http://localhost:8010/` against the Business Mentors Association's training CRM (`~/work/ui-phase6/scripts/local_association.sh`, started by Doug in his own terminal). If `curl -s http://localhost:8010/healthz` does not answer, stop and ask Doug to start it. **You may not type any sign-in**: the local copy passes it to the Association's CRM, which is not a test host. Ask Doug to sign in, in the tab you work in, naming the training sign-in, and wait for "ready". Use `localhost`, never `127.0.0.1`. Ask for one sign-in at a time and finish every page that sign-in reaches before asking for the next.

**Method, per page:**
1. Open the page at a wide window (at least 1600 pixels) and take a screenshot. Then at about 1000 pixels and 700 pixels (UI-35).
2. Open every pop-up the page offers: each button, each Other Actions ▾ item, each row's actions, each tab. Screenshot each. Use Cancel or Close to leave; never press a button that saves, sends, deletes or assigns. Where a check needs a save (UI-28's after-save highlight, a failed save's message), note it as "not checked: needs a save" rather than doing it.
3. Go through UI-1 to UI-36 one rule at a time against what you see, and against the page's own HTML, CSS and script in its package's `frontend/` folder where the screenshot cannot tell (a raw `<input type="date">`, a hand-built pop-up, a page message written onto the page).
4. Write each failure as one line: the rule number, what is wrong in the member's words, where on the page, and what the rule wants instead. Group the lines under the page, the page under its application. Name a failure you inferred from the code but did not see as "inferred from the code".
5. Note what passes only where it is in doubt, so the reader knows it was looked at.

**The pages** (from each package's `frontend/` folder; the public forms and their result pages included):
- The home page (`portal/`), its event page, My settings, Help and its About, What's new and the two report forms.
- Client Management, Partner Management and Funder Management (`sessions/`): the list, a record, every tab, every pop-up, the email composer.
- Client Administration (`assignments/`), Mentor Administration (`mentoradmin/`), My Mentor Profile (`mentorprofile/`).
- Workspace Directories (`directory/`): each grid, the Contact, Company and Mentor record pages.
- My Email (`myemail/`), Submission Admin (`ops/`), the activity page (`activity/`).
- Analytics (`analytics/`): the dashboards and the Manage view.
- Event Administration (`events/`) and its previews; the public `/webinars/` page.
- Marketing Management (`campaigns/`): campaigns, lists, list members, calls.
- Chapter News (`news/`), the Ambassador Program (`ambassador/`).
- Training: the course center, a course, a course record, the report (`courses/`).
- System Settings (`setup/`), User Administration (`users/` and its contact links and health pages), Server Administration (`servers/`). These need a CRM administrator: ask Doug whether to cover them and with which sign-in.
- The public forms (`forms/client_intake`, `info_request`, `newsletter`, `partner`, `sponsor`, `volunteer`), the survey pages (`surveys/`) and the password pages (`passwords/`). Open them without signing in; never submit one.

**Stopping points.** Stop and report after each sign-in's pages are written into the findings file: the pages covered, the number of failures by rule, the three most serious, and anything you could not check. Wait for Doug's word before asking for the next sign-in.

**Rules for this session:**
- Commit the findings file in `~/work/ui-phase6` after each stopping point, with a revision bump and a change-log row. Do not push; Doug says when.
- Never change a CRM record. Never submit, save, send, assign or delete.
- A rule you think is wrong or unclear goes in a section "Questions for Doug" at the end of the findings file, never silently applied or ignored.
- Every reply opens with the time read from `date`.

**Finished when** every page above is either in the findings file or listed as not checked with the reason. The final report gives the totals by application and by rule, and names the order in which you would convert the applications in phase 6, with the reason.

---

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-10-26 17:44 | Claude (Claude Code) | Created at Doug's request: a separate session audits every rendered page against UI-1 to UI-36 before phase 6. |
