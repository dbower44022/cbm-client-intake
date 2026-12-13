# Prompt — audit every page against the UI standards

Last Updated: 12-10-26 17:56 · Revision 0.2 — change log at the end.

Paste everything below the line into a new Claude Code session started in `~/work/ui-phase6`.

---

Operating mode: DETAIL.

**Goal.** Check every page and every pop-up of the cbm-client-intake applications against `UI-STANDARDS.md` (UI-1 to UI-36, revision 0.25 or later), and write each failure into a new file, `~/work/ui-phase6/prds/ui-standards-page-audit.md`. This is an audit: change no application code. Phase 6 of `prds/ui-standards-build-plan.md` builds from this audit, and it lets Doug review each screen once.

**Do not write to `~/work/ui-phase6/prds/ui-standards-phase6-findings.md`.** Another session writes to it. Doug merges the two files later.

**You are the orchestrator.** The audit has two halves:
- **The code half** runs in parallel, in subagents.
- **The rendered half** runs in this session, one page at a time.

They cannot both run in parallel: there is one Chrome window, resizing it resizes every tab, and the browser holds one sign-in at a time.

**Read first, in this order:**
1. `~/work/ui-phase6/UI-STANDARDS.md`, the whole file, with the Read tool.
2. `~/work/ui-phase6/prds/ui-standards-phase6-findings.md`. Its rulings section binds you: My Mentor Profile's two colour-coded checkboxes stay as they are (Doug, 12-10-26), so never list them. Its failures for My Mentor Profile, Ambassador Activity and Shared pieces (the footer's missing space) are already found. Do not list them again. Add only new failures under those headings.
3. `~/work/ui-phase6/prds/ui-standards-build-choices.md`: choices already made in Doug's place. A page that follows a choice has not failed.
4. `~/work/ui-phase6/training/training-guide.md` § Sign-ins: which training sign-in reaches which application.

**What is already built, and must not be reported as missing on each page.** Seven switches are on in the local copy: `UI_LOOK`, `UI_POPUPS`, `UI_HEADER`, `UI_GRIDS`, `UI_PILOT`, `UI_COURSES`, `UI_HELP`. They supply:
- the shared header and the menu
- Help, Back to and Close
- the shared pop-up
- double-click copying, grid memory and the keyboard

Report a failure of one of those shared pieces once, under "Shared pieces", not on every page. The designed View screen and Edit pop-up exist only on the Workspace Directories' Company record (the pilot).

**How to write a failure.** Write it on one line:
- the rule number
- what is wrong, in the member's words
- where it is on the page
- what the rule wants instead

Group the lines under the page, and the pages under their application. Mark a failure found in the code but not seen as "inferred from the code". Note a pass only where it is in doubt, so the reader knows it was looked at.

## The code half — a workflow of nine subagents

Use a workflow (the Workflow tool) with one subagent for each group below. That is nine agents, within this project's guideline of fewer than 10.

Each subagent:
- reads `UI-STANDARDS.md` whole, and the three files named in "Read first", items 2 and 3
- reads its group's `frontend/` folders, and the Python that builds HTML for them
- checks each page and each pop-up against UI-1 to UI-36, one rule at a time
- looks especially for what a screenshot hides: a raw `<input type="date">`, a hand-built pop-up, a page message written onto the page, a disabled button, the browser's confirm or alert
- writes its findings, in the shape above, to `~/work/ui-phase6/prds/ui-audit/<NN>-<group>.md`, and marks every one "inferred from the code"
- puts a failure in a shared file (`frontend/shared/…`) under "Shared pieces" in its own file
- changes nothing else, and commits nothing

The groups:
1. The home page (`portal/`) and its event page; Help, About, What's new and the two report forms (`helpdesk/`, `frontend/shared/header.js`); My settings (`mysettings/`).
2. Client Management, Partner Management and Funder Management (`sessions/`): the list, a record, every tab, every pop-up; the email composer (`frontend/shared/compose.js`).
3. Client Administration (`assignments/`), Mentor Administration (`mentoradmin/`), My Mentor Profile (`mentorprofile/`).
4. Workspace Directories (`directory/`): each grid, and the Contact, Company and Mentor record pages; My Email (`myemail/`).
5. Submission Admin (`ops/`), the activity page (`activity/`), Analytics (`analytics/`): the dashboards and the Manage view.
6. Event Administration (`events/`) and its previews; the public `/webinars/` page and event registration; Chapter News (`news/`).
7. Marketing Management (`campaigns/`): campaigns, lists, list members, calls; the Ambassador Program (`ambassador/`).
8. Training (`courses/`): the course center, a course, a course record, the report; System Settings (`setup/`); User Administration (`users/` and its contact links and health pages); Server Administration (`servers/`).
9. The public forms (`forms/client_intake`, `info_request`, `newsletter`, `partner`, `sponsor`, `volunteer`) and their result pages; the survey pages (`surveys/`); the password pages (`passwords/`). `forms/event_registration` is covered in group 6, because its page comes from `events/`. `forms/prospect_response` and `forms/info_email` have no page, so leave them out.

When the workflow ends, merge the nine files into `prds/ui-standards-page-audit.md`:
- one section for each application
- one "Shared pieces" section, with duplicates removed
- "Questions for Doug" at the end

Delete `prds/ui-audit/` in the same commit as the merge. **Stopping point 1:** report the number of failures by group and by rule, the five most serious, and any subagent that failed or returned nothing. Wait for Doug's word.

## The rendered half — this session, one sign-in at a time

**The local copy.** A local copy runs at `http://localhost:8010/` against the Business Mentors Association's training CRM. Doug starts it in his own terminal with `~/work/ui-phase6/scripts/local_association.sh`.
- If `curl -s http://localhost:8010/healthz` does not answer, stop and ask Doug to start it.
- Use `localhost`, never `127.0.0.1`.

**Signing in.** You may not type any sign-in: the local copy passes it to the Association's CRM.
- Ask Doug to sign in, in the tab you work in, and name the training sign-in to use.
- Wait for "ready".
- Ask for one sign-in at a time, and finish every page that sign-in reaches before asking for the next.
- System Settings, User Administration and Server Administration need a CRM administrator. Ask Doug whether to cover them, and with which sign-in.

**Method, for each page:**
1. Open the page at a wide window, at least 1600 pixels. Take a screenshot. Repeat at about 1000 pixels, then at about 700 pixels or the narrowest width the window allows (UI-35). Say which width you reached.
2. Open every pop-up the page offers: each button, each Other Actions ▾ item, each row's actions, each tab. Screenshot each one. Leave with Cancel or Close.
3. Check the code half's lines for this page against what you see:
   - Confirm each line you saw, and remove "inferred from the code" from it.
   - Strike each line the screen shows is wrong, with one word of reason.
   - Add each failure only the screen shows.
4. Write the page's results into `prds/ui-standards-page-audit.md` as soon as the page is done, not at the end of the sign-in. This session will run past one context window. The file is where the work is kept.

**Pages you cannot fully reach:**
- **A public form's result page** appears only after a submission. Keep its code-half lines as "inferred from the code".
- **A survey or password page** needs a valid link. Check its error page only. List the rest as "not checked: needs a link".
- **Open the public forms without signing in.** Never submit one.

**Stopping points 2 and later.** Stop after each sign-in's pages are written into the file. Report:
- the pages covered
- what the screen confirmed, struck and added
- the three most serious failures
- anything you could not check

Wait for Doug's word before asking for the next sign-in.

## Rules for this session

- **Never change a CRM record.** Never submit, save, send, assign or delete.
- **Never click into or type in an editable field.** A field that saves inline writes to the CRM when you leave it. Read fields from the screenshot and the code only.
- **Where a check needs a save** (UI-28's after-save highlight, a failed save's message), note it as "not checked: needs a save".
- **Commit the audit file** in `~/work/ui-phase6` at each stopping point, with a revision bump and a change-log row. Stage and commit only that file, in one command; another session works in this folder. Do not push: Doug says when.
- **A rule you think is wrong or unclear** goes under "Questions for Doug" at the end of the audit file. Never apply it or ignore it silently.
- **Every reply opens with the time**, read from `date`.

**Finished when** every page above is either in the audit file or listed as not checked, with the reason. The final report gives:
- the totals by application and by rule
- the order in which you would convert the applications in phase 6, with the reason

---

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-10-26 17:56 | Claude (Claude Code) | Doug's review, 12-10-26. The audit writes its own file, never the phase 6 findings file, which another session writes to (option A). The session orchestrates: a nine-agent workflow does the code half, and the session does the rendered half one sign-in at a time (option A). The findings already in the phase 6 file are not repeated. Never click into an editable field. A result page, survey page or password page that cannot be reached is marked as such. Each page is written into the file as soon as it is done. Help is under `helpdesk/` and My settings under `mysettings/`. Event registration added; `prospect_response` and `info_email` left out by name. The narrowest width allowed is accepted. |
| 0.1 | 12-10-26 17:44 | Claude (Claude Code) | Created at Doug's request: a separate session audits every rendered page against UI-1 to UI-36 before phase 6. |
