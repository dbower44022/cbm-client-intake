# 179 — Review email templates before release

Last Updated: 12-30-26 15:35 · Revision 1.0 (approved by Doug, 12-30-26 15:35: "approved as written") — change log before *Tasks for the coordinator*, because the tasks must come last.

## The problem, in Doug's words

"We have a group of users that want to review the template and make suggestions before it is released." The group is "the association marketing group". The review covers "Both shared and local. There may be multiple users in the marketing team that want to review a local email template." (12-30-26)

## Terms

- **Email template**: a ready-written email with a name, subject, body and optional category and attachments, kept in a chapter's CRM (`EmailTemplate`).
- **Local template**: one written by a chapter and used in that chapter only.
- **Shared template**: one written on the central system and released to every chapter.
- **Local version**: a chapter's own wording of a shared template, which replaces the shared one in that chapter.
- **Named template**: one a feature finds by its exact name (`comms/template_editor.named_templates()`).
- **Draft**: wording that has not been released. No email window and no automatic email can use it.
- **Release**: putting approved wording into use.

## Facts

- No draft state exists. A save in the template editor writes to the CRM at once, and the email windows list templates without looking at a status. Verified in `comms/template_editor.py` and `comms/templates.py`, 12-30-26.
- Templates are separate in each chapter's CRM. The central system holds none. Verified in the code, 12-30-26.
- The editor opens for the teams of Event Administration, Marketing Management, Submission Admin, Client Administration and Mentor Administration, not only marketing. Verified, `comms/template_editor_router.door_teams`.
- The partner and funder Discussion stores plain-text comments that are only ever added to, keyed to any kind of record (`record_comment`). It holds no pictures. Verified, `core/store.py`.
- Help's report form takes a picture of the page without a browser prompt, scaled to fit 1.5 MB (`capture` in `frontend/shared/reportform.js`). Verified. It is private to that file today.
- No tool for drawing on a picture was found in the application. Inferred from a search of the shared scripts, 12-30-26.
- The central system already has roles for writing and approving courses, where nobody approves a draft they saved, and chapters fetch published courses on their regular check-in. Verified, `central/access.py`, `central/CLAUDE.md`, `courses/sync.py`.
- Preview uses the CRM's own `prepare` action, which takes the id of a template stored in the CRM. Verified, `comms/templates.parse_template`. A draft kept outside the CRM therefore cannot be previewed that way.
- The CRM administrator sign-in used for provisioning is on the web component only; the worker does not hold it. From `CLAUDE.md`, § *Deployment*; not read on a live system.
- The software brings starting wording: eight event templates (`events/email_templates.py`), the resources link (`resources/client_link.py`), and the mentor assignment notice, which each CRM must hold (`scripts/preflight_crm.py`). Verified. The coordinator saw on 12-29-26 that the notice on the Association's system is signed "Cleveland Business Mentors", and that a new chapter gets it with an empty body (`OPEN-ITEMS.md` #150 (5)); not re-read here.
- `[[orgName]]` and `[[orgAbbr]]`, the chapter's own name and its short form, are filled only in the event emails and the resources link. No code that fills them in an ordinary email window or the mentor assignment notice was found. Verified by a search of `events`, `comms`, `resources`, `assignments`, `campaigns` and `ops`, 12-30-26.
- Whether the applications' own CRM account may create and edit email templates at each chapter was **not read**. Task 5 must read it first.

## Rulings

All by Doug, 12-30-26.

- **RT1 — Shared and local templates are both reviewed, by the same process.** "Both shared and local." The Association's marketing group reviews shared templates; the chapter's marketing team reviews local ones. Cost: two places to build.
- **RT2 — Suggestions are made in a Discussion section with marked-up pictures.** "a user discussion section much like we use for partners and funders that could include marked up screen shots or text boxes". Not chosen: comments attached to selected words, and suggested rewordings to accept or reject.
- **RT3 — The picture is marked up in the application, and pasting one made elsewhere is allowed.** "mark up in the application, with pasting also allowed." Cost: a drawing tool to build and maintain.
- **RT4 — One approval from someone other than the author is needed, for shared and local alike.** "one approval from someone else, same rule for both". Open comments are shown before approving. Cost: one quick approval is enough.
- **RT5 — Each chapter chooses whether local templates need approval; the default is that they do.** "each chapter chooses, with approval required by default". Shared templates always need it. Cost: where it is on, a small correction waits for a second person.
- **RT6 — A chapter may change a shared template by making a local version.** "yes, by making a local version". It goes through the chapter's own review. When new shared wording is released, the chapter is told, sees the two side by side, and keeps its version or returns to the shared one. Cost: the chapter no longer gets improvements automatically.
- **RT7 — Everyone in the group sees a Reminder on the home page; only the people the author names also get an email.** Option C. Cost: with nobody named, no email goes out.
- **RT8 — The starting templates that come with the software are reviewed by the Association's marketing group, as the first shared templates.** "the association marketing group, as the first shared templates". Cost: a first round of about ten templates, and it waits for the second part of the build. Not chosen: each chapter corrects its own.

## Decided without a stop (announced)

Told to Doug in the discussion, open to his correction:

- The approved wording stays in use until new wording is released.
- A reviewer may press *Return with comments*. The author changes the draft and sends it again.
- Reviewers comment and do not edit. Anyone who saved the draft since the last release counts as an author and cannot approve it.
- Comments are kept after release, each marked open or dealt with. A comment's text is never edited.
- Templates already in use at a chapter count as approved there. The starting wording that comes with the software is reviewed as shared templates (RT8).
- A CRM administrator who edits a template in the CRM bypasses the review. The application shows that the wording changed outside it, and does not prevent it.
- Local reviewers are the Marketing Admin Team. Shared reviewers hold a central role, reached through their own chapter's sign-in.
- Local review is built first, shared templates second.

Decided while writing this plan, **new to Doug**:

- **Only email templates are covered.** Emails whose wording is in the code (passwords, surveys, alerts) are not.
- **Members of the other teams that open the editor may still write drafts**, but only the Marketing Admin Team approves. A CRM administrator may also approve, never their own draft.
- **Approve and Release are two steps.** After approval, the author or the approver presses *Release*, so the timing can be chosen. A change after approval cancels the approval.
- **Deleting a template needs no approval.** The present rules stand: a named template cannot be deleted.
- **The first shared release never overwrites a chapter's own wording.** Where a chapter already has a template of that name with different wording, that wording becomes its local version, and the chapter is asked to compare.
- **A shared template names the chapter only by `[[orgName]]` or `[[orgAbbr]]`**, and the application fills both in every template it sends. Releasing a shared template that contains a chapter's name in plain words is stopped with the reason.
- **A new chapter receives the released shared templates.** The wording in the program files is then used only where a chapter is not connected to the central system, and each release copies the approved wording back into them, as courses are.
- **Retiring a shared template removes it from no chapter.** It becomes the chapter's local template.
- **The central system shows which chapters have a local version**, by name and date, not its wording.
- **One central role, *Marketing*, both writes and approves** shared templates. RT4 prevents self-approval.

## The design

**Drafts live in the application database, and the CRM holds only released wording.** Every sender and every email window then keeps working unchanged, and an unapproved word cannot be sent. The cost is that the template's history sits in two places. It replaces decision 1 of `prds/email-template-editor-plan.md` ("No copy of a template is kept in the application database") while the switch is on.

**The states of a draft:** *Draft*, *In review*, *Returned*, *Approved*, then released, when the draft closes and its version becomes the released one. One open draft per template; a second person who opens it works on the same draft. A save names the version it started from and is refused in words if someone saved in between. Each save has a version number, and every comment and picture carries the number it was made on.

**On release**, the application reads the CRM's wording again. If it no longer matches what the draft started from, someone changed it in the CRM: release stops and shows both wordings. Otherwise it writes as the signed-in member; a new template takes its author as assigned user, as today.

**Preview of a draft** must be proved in task 1. The CRM's `prepare` needs a stored template, so the first thing to try is a short-lived copy marked Inactive, prepared and then deleted, with leftovers cleaned up and never listed. If that is not reliable, the application fills the contact's own fields itself and says that the rest is shown unfilled. Reviewers see the draft filled with an invented person, never a real client, so no client's details enter a picture.

**The picture** is of the filled draft, taken with the report form's method moved to a shared script. The reviewer adds boxes, arrows and text boxes, moves or removes them, and posts. A pasted or chosen PNG or JPEG takes the same tool. The picture is stored flat, 1.5 MB at most, with a written description, and opened only through a route that checks the reader.

**On screen:** a draft's state is a coloured word (UI-20); every action stays pressable and explains a refusal in a pop-up (UI-8), so an author who presses *Approve* is told why a second person must; the drawing tool is a large pop-up with a keyboard way to place and remove a mark (UI-18, UI-34).

**Shared templates** have the same states, Discussion and picture tool on the central system. A released shared template gets a revision number. Each chapter asks for changes at its regular check-in, as it does for courses, and keeps the last copy when the central system does not answer. It writes the new wording to its CRM unless the chapter has a local version. The central system sends no email: it answers who is waiting, and the person's own chapter shows the Reminder and sends the email.

## Deliberately left out

- Mentors writing templates (ruling E2 of 12-08-26 stands).
- Comments tied to selected words, and accepting or rejecting a suggested rewording.
- Review of email wording that is in the code.
- A deadline for reviews, and repeated email about a waiting one.
- Copying a chapter's local template into the shared set. The author pastes it in.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-30-26 15:25 | Claude (Claude Code, design session) | First version, from the discussion with Doug on 12-30-26: rulings RT1 to RT7, the announced decisions, the design, six tasks. |
| 0.2 | 12-30-26 15:28 | Claude (Claude Code, design session) | Ruling RT8, from the coordinator's kickoff: the starting templates are the first shared templates. Two facts on them, two decisions that follow (the chapter's name as a placeholder; new chapters), and tasks 4 and 5 extended. |
| 1.0 | 12-30-26 15:35 | Claude (Claude Code, design session) | Approved by Doug as written. No other change. |

## Tasks for the coordinator

Build in this order. The tasks share files, so no two run side by side. Every page change reads `UI-STANDARDS.md` first.

1. **Name:** local-drafts
   - **What it delivers:** a member writes or changes a template as a draft and sends it for review; a second person approves or returns it; it is then released. The approved wording stays in use until release (RT1, RT4, RT5).
   - **Touches:** `comms/template_editor.py`, `comms/template_editor_router.py`, a new `comms/template_review.py` holding every rule, a store and a migration, `frontend/shared/template-editor.*`, `core/config.py`, `core/settings_registry.py`, `core/sandbox_reset.py`.
   - **Depends on:** nothing.
   - **Switch:** `TEMPLATE_REVIEW`, off by default; off, the editor saves as today. A second setting, `TEMPLATE_APPROVAL_REQUIRED`, on by default (RT5); off, the author sees *Release* and *Send for review*. Switching `TEMPLATE_REVIEW` off leaves drafts stored and unused.
   - **Changes to a chapter's system:** none expected. If preview by a short-lived copy needs a grant, stop and report it.
   - **Checks:** tests that an author cannot approve; that a save after approval cancels it; that a draft appears in no email window and no automatic email; that a wording changed in the CRM stops the release; that attachments follow the draft; that every action reaches the action log with old and new values. Live on the Association's system with two non-administrators: write, return, change, approve, release.
   - **Stop for Doug:** the editor with a draft in each state, on a local copy.

2. **Name:** discussion-pictures
   - **What it delivers:** the Discussion beside a draft, with comments marked open or dealt with, *Mark up this template*, and pasting a picture (RT2, RT3). The approval pop-up lists open comments (RT4).
   - **Touches:** a new shared script for the Discussion and one for the picture tool, `frontend/shared/reportform.js` (its picture method moved out, behaviour unchanged), `frontend/shared/template-editor.*`, `comms/template_review.py`, `comms/template_editor_router.py`, a migration, `core/sandbox_reset.py`.
   - **Depends on:** 1.
   - **Switch:** `TEMPLATE_REVIEW`.
   - **Changes to a chapter's system:** none.
   - **Checks:** a picture over 1.5 MB or of another type is refused in words; a reader outside the teams gets no picture; the version is shown on each comment; the report form still takes its picture. Live: mark up, paste, post, and mark as dealt with.
   - **Stop for Doug:** he marks up a template himself on a local copy.

3. **Name:** review-reminders
   - **What it delivers:** the Reminder for the whole group, an optional choice of people who also get an email with a link, and a Reminder to the author when the draft is approved or returned (RT7).
   - **Touches:** `portal/needs.py`, `portal/reminder_store.py`, the portal's Reminders loading, `comms/template_review.py`, `frontend/shared/template-editor.js`.
   - **Depends on:** 1 and 2 (shared files).
   - **Switch:** `TEMPLATE_REVIEW`.
   - **Changes to a chapter's system:** none.
   - **Checks:** the author gets no request to review their own draft; the Reminder ends on approval, return or withdrawal; email goes only to the people named, at their chapter address, and a training address is skipped. Live as a Marketing Admin sign-in.
   - **Stop for Doug:** no stop.

4. **Name:** central-templates
   - **What it delivers:** the central system's *Email templates* tab: write, discuss, mark up, approve and release a shared template, retire one, and see which chapters have a local version. The *Marketing* role (RT1, RT4). The starting templates loaded once as drafts, by a script with a dry run, for the group's first review (RT8).
   - **Touches:** `central/access.py`, `central/contract.py` (a new minor version; take the next number free at build time), `central/router.py`, `central/frontend/`, a new `central/templates/`, a new `scripts/import_templates_to_central.py`, a migration, `central/CLAUDE.md`, `core/config.py`, `core/settings_registry.py`, `core/sandbox_reset.py`.
   - **Depends on:** 1, 2.
   - **Switch:** `CENTRAL_TEMPLATES`, off by default; off, the endpoints answer 404 and the role is not offered.
   - **Changes to a chapter's system:** none. On production central: the switch, the role granted to each person Doug names, and the starting templates loaded. Each on its own go.
   - **Checks:** the self-approval rule; the approval rule cannot be switched off here; someone without the role gets 403 in words; an older chapter is answered as before; a shared template with a chapter's name in plain words is not released; the loading script run twice adds nothing.
   - **Stop for Doug:** the tab on a local copy.

5. **Name:** shared-in-chapters
   - **What it delivers:** released shared templates arrive in each chapter; *Make a local version*; the notice of new shared wording with both side by side and *Keep ours* or *Use the shared one* (RT6); shared review requests shown and emailed by the person's own chapter (RT7); `[[orgName]]` and `[[orgAbbr]]` filled in every template sent; a new chapter set up with the released templates (RT8).
   - **Touches:** `reporting/service.py`, a new `comms/template_sync.py`, `comms/templates.py`, a new `scripts/export_templates_from_central.py`, `events/email_templates.py` and `resources/client_link.py` (wording only), `comms/template_review.py`, `frontend/shared/template-editor.*`, `portal/needs.py`, a migration, `core/config.py`, `core/settings_registry.py`, `core/sandbox_reset.py`.
   - **Depends on:** 3, 4.
   - **Switch:** `TEMPLATES_FROM_CENTRAL`, off by default. Off, nothing more arrives and the templates already received stay in use.
   - **Changes to a chapter's system:** possibly one: the applications' CRM account may need create and edit on `EmailTemplate`. Read each CRM first. If needed, a merge-only script with a dry run, modelled on `scripts/migrate_template_category_role.py`, and a handoff file; each system on Doug's own go.
   - **Checks:** a chapter's different wording under the same name is never overwritten; a local version survives a new shared release; the central system being unreachable changes nothing; each chapter's own name appears in the mentor assignment notice and in an ordinary email; after the Association's nightly reset the shared templates arrive again. Live at the Association: release, receive, make a local version, release again, compare.
   - **Stop for Doug:** the side-by-side comparison, on the Association's system.

6. **Name:** guides
   - **What it delivers:** `event-administration.md` and `email-management.md` updated, the *Writing email templates* course extended with review and approval, and a guide page for the Association's marketing group.
   - **Touches:** those two guides, the course on the central system (`training/email-templates/` is written by the export), `DOCUMENTATION-INDEX.md`.
   - **Depends on:** 3 for the local part, 5 for the shared part.
   - **Switch:** none; documents only. Undone by reverting the text.
   - **Changes to a chapter's system:** none.
   - **Checks:** the course taken from start to end as a training sign-in.
   - **Stop for Doug:** he reads the guide sections before the switches go on in production.
