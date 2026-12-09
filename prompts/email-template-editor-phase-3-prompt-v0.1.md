# Kickoff prompt — email templates in the application, phase 3: the course rewritten

Last Updated: 12-09-26 00:17 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-09-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session builds phase 3 of `prds/email-template-editor-plan.md` (revision 1.4; stops 1 and 2 passed 12-09-26). Its one stopping point is **stop 3**, at the end. Between the start and stop 3, work proceeds without asking, except for a decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout and push to `main`.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Run the full test suite after the final rebase. Commit only this session's files. When the work is ready, say so and push only when Doug asks.

## Read first

- `prds/email-template-editor-plan.md` in full: Doug's rule (users never sign in to the CRM), rulings E1 (B) and E2 (A), the twelve decisions in § 4, and § 5 (what the CRM holds and what the editor offers).
- `OPEN-ITEMS.md` #110 item (1): the editor's state, the category read grant, stop 1's failure and fix (v0.410.2: a new template is assigned to its maker).
- `training/CLAUDE.md` in full: how a course is written: `course.yaml`, the step shape, a draft at 0.x, what raising to 1.0 means for the reminder, and the revision row a returning reminder shows.
- The current course, `training/email-templates/course.yaml` and `email-templates.md` (draft 0.1). Every section but section 4 happens in the CRM. Section 4 is the email window in Submission Admin.
- `prompts/email-templates-course-resume.md`: the old rehearsal plan, **superseded by this prompt**. Its steps 3.7 (*Assigned User*) and 5.2 (the CRM's delete menu) no longer apply.
- The editor, which the course now teaches: `frontend/shared/template-editor.html`, `.js` and `.css`, `frontend/shared/template-door.js`, `comms/template_editor.py`. Take every button label, heading and message from the code, never from memory.
- The two guides phase 2 changed, which the course must agree with: `event-administration.md` § *Follow-up emails* and `email-management.md` § 5.
- The stop 1 runbook page, https://claude.ai/artifact/DXtSGt97Fr3yZs59J3XU3Y: its steps were run by Doug against the live editor on 12-09-26 and passed, so its wording of each screen is proved.
- `training/demo-records.md`: the contact to preview against (Dana Whitcomb, Brightline Bakehouse).

## What phase 3 builds

1. **The course rewritten so it never leaves the application.** No private-window CRM sign-in, no `{{training_crm_url}}`, no CRM screen. The trainee signs in to the application once, as the Marketing Admin training sign-in (Mark Marketing on the Association's system), and stays there. Suggested order, kept to the same 45 minutes:
   1. **Open the editor from Event Administration**: the *Email templates* button, the grid, *Showing the event emails only*, *Show every template*.
   2. **Read a real template**: EventConfirmation. Its subject and body, its `[[…]]` application placeholders and `{…}` CRM placeholders, and why its name is read-only.
   3. **Write a template from scratch**: *New template*, a name built from the trainee's initials plus `Practice`, a category (*Client Services*; the Marketing Admin Role reads categories since 12-08-26), a subject with `{Person.firstName}`, a body with one bold phrase. Then a deliberate `{{eventName}}` to read the refusal, corrected before saving.
   4. **Preview it** against Dana Whitcomb.
   5. **Use it** in Submission Admin's email window, then close without sending. Keep today's section 4, checked against the current window.
   6. **Delete it** in the editor: *Other actions ▾*, *Delete*, the pop-up. Show also that EventReminder refuses deletion, and why.

   The old step 3.7, *check the assigned user*, is dropped: the editor assigns a new template to its maker (v0.410.2).
2. **Raised to revision 1.0** in `course.yaml` and the change log, so the course is no longer a draft. Its 1.0 row says what a returning trainee needs to know: the course now stays inside the application.
3. **The hold lifted.** The course stays behind Event Administration's *Training* button (`applications: [events]`). Changing that list is a decision for Doug, not this session.
4. **No CRM sign-in left anywhere in the course or its guides list.** A test, or an addition to an existing course test, fails if `training/email-templates/` mentions `training_crm_url` or a CRM screen path such as `/#EmailTemplate`.
5. `CHANGELOG.md` entry and a version bump; the full test suite passing; `OPEN-ITEMS.md` #110 (1) and the plan's § 5 updated.

Not in phase 3: any change to the editor itself. A defect found while writing is reported to Doug with its evidence. It is fixed only on his yes.

## Before stop 3: read the training system

On the Business Mentors Association's system, read (never change) the `EmailTemplate` records through `scripts/espo_admin.py` and report any practice template left behind. Delete one only on Doug's yes.

## Stop 3

Commit, then hand Doug a step-by-step page (the `instruction-discipline` skill) for his rehearsal on the Association's system after the push. The page names the computer, the private window and the Mark Marketing sign-in, opens the course from Event Administration's *Training* button, and takes him through every section. Its report-back line asks, for each section, for any screen that differed from the course's *You should see*, and the name of the practice template he made. Wait for his report. Correct the course from it, and close phase 3 only when he says it passes.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-09-26 00:17 | Doug | Approved as written. |
| 0.1 | 12-09-26 00:15 | Claude (Claude Code) | Drafted after stops 1 and 2 passed (Doug, 12-09-26: "go"). |
