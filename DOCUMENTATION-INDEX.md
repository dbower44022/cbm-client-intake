# Documentation index

Last Updated: 01-01-27 12:58 · Revision 0.9 — change log at the end.

Every guide and runbook in this repository and what it covers. The rules about documentation (where status lives, the docs-site sync check, the plan documents, the CRM build handoffs) stay in the root `CLAUDE.md`, section *Documentation*.

| Doc | What it covers |
|---|---|
| `README.md` | Repo overview; how to run locally / add a form |
| `DEPLOYMENT.md` | Engineer deploy runbook, env vars, reliability ops, backups |
| `STAFF-DEPLOYMENT-GUIDE.md` | Console-only companion for CBM staff |
| `SYSTEM-ADMIN-TROUBLESHOOTING.md` | **Verify + troubleshoot the whole platform without an engineer** — health check, weekly sweep, symptom index, the safe-remediation toolkit and its off-limits list. Audience: EspoCRM Admin + DO console, no CLI |
| `CHAPTER-WEBSITE-SETUP.md` | Runbook: connecting a chapter website — the Website group, the images, the switches, a campaign link to a website page, and switching it all off. Plan: `prds/chapter-website-plan.md` |
| `server-administration.md` | **Server Administration** (`/servers/`): switching it on, the tokens, adding a server, every reason on a card and what to do, the action menu and the safety copy, the alerts |
| `chapter-website-integration-guide.md` | **For chapters' web people**: what the applications offer a public website, what to send first, embedding a form on Squarespace, WordPress, Wix, Google Sites or plain HTML (the frame and its height script), checks, and the pages still to come. Draft |
| `SYSTEM-SETTINGS-SETUP.md` | `/setup` activation + use: the override model, the denylist, temporary and scoped changes, the Reminders tab (which home page reminders show, their days and the contact rules, step by step), the environment diff, the ops jobs, break-glass |
| `intake-processing-overview.md` | Plain-language capture → worker → CRM pipeline, per-form records, where each intake kind gets worked |
| `data-model.md` | **ERD reference** — the CRM entity model, the 18 Postgres tables, the soft key that joins them, and the cardinality rulings. **Published to the docs site** as *Data Model → How the data is structured* — keep the two in sync |
| `mentor-administration.md` | `/mentoradmin` functionality + the completeness rules |
| `user-administration.md` | User Administration (`/users`) for CRM administrators: the list, an account's tabs, making and editing, other actions, logins and their Contacts, account health. Draft, to be published after Doug's review |
| `mentor-directory.md` | Mentors directory + the read-only mentor profile page |
| `training/training-guide.md` | **Delivering a training session**: who to sign in as, the per-audience walkthroughs, what to tell the room, and how the overnight reset behaves. **Published to the docs site** as *Training Sandbox → Running a training session* — keep the two in sync, and note the published copy omits the sign-in usernames because that site is public |
| `training/demo-records.md` | The data reference behind that guide — which record to open for each user type, and what is on each of its tabs |
| `SANDBOX-RESET.md` | The training sandbox: the nightly restore, containment, capturing and re-baselining |
| `address-paste.md` | Staff guide to pasting a whole address into one box |
| `chapter-colours.md` | **Changing a chapter's colours**: the colour file, entering its address at `/setup`, where each of the four colours appears and what stays fixed, the check, the undo. Companion to deployment guide step 6.5 |
| `birthday-greetings.md` | The portal birthday celebration, rules, and how to test it without touching data |
| `email-management.md` | **Umbrella** email reference; links to the deep-dives |
| `email-template-review.md` | **Reviewing an email template before it is released**, for staff who write them: drafts, the Discussion, approval, release, the reminders. Read by the help assistant only where `TEMPLATE_REVIEW` is on. Draft for Doug's review |
| `shared-email-templates.md` | **The network's shared email templates in a chapter**: a local version, comparing it with new shared wording. Read by the help assistant only where `TEMPLATES_FROM_CENTRAL` is on. Draft for Doug's review |
| `shared-templates-marketing-guide.md` | **For the Association's marketing group**: writing, reviewing and releasing the templates every chapter receives, on the central system. Not read by the help assistant. Draft for Doug's review |
| `client-record.md` | **A client's record**, for mentors: where a phone number or an email address is shown, and how to correct it. Read by the help assistant. Draft for Doug's review |
| `communications-tab.md` | The session tools' Communications tab |
| `submission-email-flow.md` | Inbound info@ → queue and outbound respond-to-a-form lifecycles |
| `submission-admin.md` | `/ops` work queue, resolution workflow, conversations |
| `analytics-guide.md` / `ANALYTICS-SETUP.md` | Analytics user guide / activation runbook |
| `marketing-management.md` | **Marketing Management**, for marketing staff: the Leads tab in brief and adding one lead by hand. The other tabs are still to be written |
| `event-administration.md` / `EVENTS-SETUP.md` | Events staff guide / activation + 20-min test script |
| `ambassador-program-overview.md` / `ambassador-program.md` / `ambassador-activity-crm-handoff.md` | Ambassador Program: how it works (leaders, board) / user guide (members, program team, administrators) / its CRM build. Demo course: `training/ambassador-course/` |
| `GDRIVE-DOCS-SETUP.md`, `GCAL-GOOGLE-SETUP.md`, `GMAIL-INTEGRATION-GUIDE.md` | Google integration activation runbooks. `GCAL-GOOGLE-SETUP.md` also covers session invitations (`SESSION_INVITATIONS`, #140): switching them on, what a member sees when a session's invitation is sent or updated, the transcript choice, and what to tell members |
| `prds/CBM_Client_Intake_Requirements_Specification.md` | What the client-intake process must do (the formal spec) |
| `prds/CBM_Client_Intake_Technical_Design.md` | How it is built — deployment §6, open issues §7, EspoCRM mapping §3 |
| `prds/v2/` | The V2 reliability platform specs (requirements, technical design, operations guide) |
| `email-executive-summary.md` | Published to the docs site as the Email Guide — **keep the two in sync** |
| `training-courses.md` | Training courses: members (the Training button, the reminder, a course page, I need help), the report team (the training report, its download, help questions by step) and administrators (the settings). **Published to the docs site** as *Training Courses → Training courses — user guide* — keep the two in sync. How a course is written and published: `course-editor-guide.md` |
| `course-editor-guide.md` | **The course editor**, for trainers and course approvers on the central system's Courses tab: the roles, creating and editing a course, Insert ▾, the checks at save, the preview, pictures, publishing a minor revision, asking for and giving approval, returning, retiring, *Review this draft* and its budget. Draft, to be published after Doug's review |
| `my-settings.md` | **My settings** member and administrator guide; draft, to be published to the docs site after Doug's review |
| `home-reminders-guide.md` | **Reminders on the home page**, for every member: what each reminder means, what clears it, what dismissing does, and what differs between chapters. Read by the help assistant |
| `business-evaluation-guide.md` | The staff user guide to Business Evaluation and feedback surveys, the whole journey; draft, to be published to the docs site after Doug's review. Its course is `training/evaluation-staff-course/` |
| `resources-guide.md` | **Resources**: every member (find, open, rate, flag, suggest, the file rules, the assistant and what is recorded), mentors (a client's link), the chapter's resources committee, and the central Committee and administrators. Draft, to be published after Doug's review. Going live: `prds/158-resources-rollout.md` |

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.9 | 01-01-27 12:58 | Claude (Claude Code, helper 179-review-email-templates) | The three guides of email template review and shared templates (#179). |
| 0.8 | 01-01-27 12:00 | Claude (Claude Code, helper 175-180-small-faults) | New row for `client-record.md` (item 174). |
| 0.7 | 12-31-26 16:17 | Claude (Claude Code, finishing session 155) | New row for `marketing-management.md` (topic 155, task 4). |
| 0.6 | 12-29-26 13:27 | Claude (Claude Code, helper 164-reminder-guides) | New row for `home-reminders-guide.md` (topic 164). |
| 0.5 | 12-29-26 13:26 | Claude (Claude Code, helper 164-reminder-guides) | `SYSTEM-SETTINGS-SETUP.md`'s description names its Reminders tab section (#164, task 6). |
| 0.4 | 12-24-26 01:51 | Claude (Claude Code, helper 158-guide) | New row for `resources-guide.md` (topic 158, task 11). |
| 0.3 | 12-19-26 02:39 | Claude (Claude Code, helper 145-course-editor) | New row for `course-editor-guide.md` (topic 145, task 8); the `training-courses.md` row points to it for how a course is written. |
| 0.2 | 12-17-26 17:48 | Claude (Claude Code) | `GCAL-GOOGLE-SETUP.md`'s description names its new section on session invitations (#140, task 7). |
| 0.1 | 12-15-26 00:37 | Claude (Claude Code) | Moved verbatim from the root `CLAUDE.md` (open item 133, Doug's choice of option A, 12-15-26), which had passed its limit of 80,000 characters. |
