# The course editor — guide for trainers and course approvers

Last Updated: 12-19-26 02:41 · Revision 0.2 — see change log at the end.

Training courses are written and published on the central system, on its **Courses** tab, and every chapter shows the newest published revision. This guide is for the two people a course passes through: the **trainer**, who writes it, and the **course approver**, who approves a significant revision. How members take a course, and the settings each chapter holds, are in `training-courses.md`. The design and Doug's rulings are in `prds/145-course-editor-plan.md` (CE1 to CE8, D1 to D12).

**Status.** Draft for Doug's review (topic 145, task 8). Written from the built screens (`central/frontend/courses.js`) and their rules (`central/courses/workflow.py`, `editor.py`, `review.py`); a tester has not yet walked it on the Association's test central system.

## Terms

- **Central system**: the one system every chapter is connected to for central services. It holds the courses. Members open it from their own chapter.
- **Trainer**: a central system role. A trainer creates a course, edits its draft, publishes a minor revision, asks for approval of a significant one, withdraws that request, and asks for a course to be retired.
- **Course approver**: a central system role. A course approver approves or returns a revision waiting for approval, and approves or refuses a retirement. A course approver never decides a draft they saved since the course was last published, or a retirement they asked for. One person may hold both roles.
- **Draft**: the course as the trainers are changing it. Only trainers and course approvers see a draft. Each course has one draft, which any trainer may edit. Every save is kept as a numbered **draft version**.
- **Published revision**: the revision every chapter shows. A **minor revision** (1.2 to 1.3) asks nobody to take the course again. A **significant revision** (1.2 to 2.0) asks everyone who completed the course to take it again. A course below 1.0 is shown to members marked *Draft*: its completion is recorded, but it never reminds anyone.
- **Training system**: the system the course exercises run on, the Business Mentors Association's today. Write every step to match its screens, and take every screenshot there.

## Getting the role

A central services administrator grants the role on the central system's **People** tab. A person appears on that tab the first time they click **Central services** on their own chapter's home page, so they open it once before the role can be granted.

1. The person opens their chapter's home page and clicks **Central services**.
2. The administrator opens the **People** tab, chooses the person's row, and presses **Grant a role**.
3. The administrator chooses **Trainer** or **Course approver** and presses **Grant role**.

The role is in force on the person's next request. A person who holds only a course role opens Central services straight onto the **Courses** tab. Anyone else who opens that tab is told: *The Courses tab is for trainers and course approvers. Ask a central services administrator for the Trainer or Course approver role.* The tab is only on the page while the central system's *Central services — courses* setting is on.

## The Courses tab

The tab lists every course on the central system, one row each, with the shared toolbar above it. The columns are **Course**, **Revision** (*Not published* until the first publish), **Status**, **Last published**, **Last edited** (when, and by whom), **Runs on** and **Id**.

**Status** is one of five words:

- *Published*: the published revision is the latest text; no draft is open.
- *Draft open*: a trainer has saved changes that are not yet published.
- *Waiting for approval*: a revision is waiting for a course approver. The draft is not edited until it is decided or withdrawn.
- *Retirement asked*: a retirement is waiting for a course approver.
- *Retired*: the course has left every chapter. It is never edited or published again.

**Runs on** reads *The training system* for most courses. It reads *The trainee's own chapter* for a course whose exercises open the trainee's own chapter, such as User Administration's. Publish such a course only after the release that changes its screens has reached the chapters.

The toolbar's **Filter** offers one filter, **Status**. On the right, **New course** creates a course, and **Open course** opens the row you clicked. Double-clicking a row also opens it.

## Creating a course

1. On the **Courses** tab, press **New course**.
2. Type the **Id**: lower case letters, digits and hyphens, such as `mentor-basics`. The id is the course's address on every chapter and never changes.
3. Type the **Title**.
4. Press **Create the course**.

The course opens in the editor as a draft at revision 0.1, with a *Before you start* text section and one section holding one empty step. Nothing reaches a chapter until you publish.

The central system refuses an id already used (*The central system already holds a course with the id …*), an id a course page uses for itself, and the two test course ids, which stay in the repository only.

## The editor

The bar at the top holds **← Back to Courses**, the course's title and status, then **Save**, **Preview**, **Publish** and **Other Actions ▾**. The line under it names the published revision, when and by whom, and the **Draft version** you are editing. Notes under that line tell you when the course runs on the trainee's own chapter, when a request is waiting, and why a course approver returned the draft.

Below come four kinds of panel, top to bottom.

**Course details.** The **Id** is shown, never edited. **Title** and **Minutes** are required. **Onboarding** chooses *Not an onboarding course* or *Mentor onboarding*; a change here always waits for a course approver. **Summary** is one or two sentences: what the course teaches, then who it is for; it fills the About column of every chapter's Training center. Then three lists of tick boxes:

- **Applications**: every application whose work the course teaches. Whoever can open one of them may take the course, and each one's Training button shows it.
- **Teams**: the jobs the course is for. They fill the Teams column; they never decide who may take the course.
- **Guides**: the user guides *I need help* reads beside the course.

**Introduction.** The text at the top of the course page.

**Sections.** A **Text section** has a **Section title** and **Text**. *Before you start* and *For the trainer* are the usual ones; *For the trainer* is folded away on the trainee's page. A **Section** of steps has a **Section title**, **Text before the steps**, its step cards, **Add a step**, and a box **Checkpoint, ending the section**. Leave the checkpoint empty for no checkpoint. Its text says what the trainee types to show the section worked, such as the reference shown.

**Step cards.** Each card shows the step's number, a **Step title**, and the five lines every step has: **Where**, **Action**, **You should see**, **If not** and **What it does**. Under them:

- **Copy boxes.** **Add a copy box** adds one. **What the box is for (optional)** labels it; **The entry to copy** holds exactly one entry, which the trainee copies with one press. Put each entry in its own box. **Remove copy box** takes one away.
- **Picture, under You should see.** See *Pictures* below.
- **Other text in this step** appears only on a step copied in from the repository that held text in no other box. It is shown in the step as written; empty it to remove it.

Text boxes keep **bold**, *italic* and `code` written as `**bold**`, `*italic*` and `` `code` ``; a line starting with `-` is a list item.

**Moving and removing.** Each section and each step card has **Move up**, **Move down** and **Remove section** or **Remove step**. The numbers follow at once. A trainee's ticks stay with their step when it moves, because each step carries a hidden key that never changes. Removing asks first; the published revision keeps the text until you publish. **Add a section of steps** and **Add a text section**, at the foot of the editor, add a section at the end.

### Insert ▾: addresses, names and sign-ins

The central system does not know any chapter's addresses or training sign-ins, so a course names them with words each chapter fills in. Never type them. Every text box has **Insert ▾**, which puts one at the cursor:

- **The training system's address**
- **This chapter's address**
- **The organisation's name**
- **The organisation's abbreviation**
- **A training sign-in**: opens *Insert a training sign-in*. Choose the role, or **A new role** and type its name, and press **Insert the sign-in**. Each chapter shows the sign-in its *Training sign-ins* setting holds for that role, with copy buttons for the username and the password. A new role works only once every chapter's *Training sign-ins* setting gains it, so tell each chapter's administrator.

## Saving and the checks at save

Press **Save**. The button reads *Saved ✓* for two seconds. A save always keeps your work, whatever the checks find.

The checks then show beside the box they concern, and a line above the course counts them: *N things need attention before this draft can be published. Each is shown beside its box.* A red message stops **Publish** until it is fixed. A grey one is a note to read; it never stops anything. The checks are:

- The title, the length (1 to 600 minutes), the summary (at most 300 characters), at least one application and at least one team are filled in.
- Every team opens at least one of the course's applications. Otherwise: *The … opens none of the course's applications (…), so its members could not take the course. Remove the team or add an application it opens.*
- Every section has a title, every section of steps has a step, and the course has at least one step.
- Every step has a title and all five lines: *Fill in Where: every step has the five lines.*
- No copy box is empty, and none holds two entries.
- Every picture has its description and is held on the central system.
- Every sign-in is written as **Insert ▾** writes it.

Three notes are grey: a sign-in for a role no course used before (*The … sign-in is new. Every chapter's Training sign-ins setting must gain it before trainees can use it.*), double braces the course pages do not fill in, and two opening braces with no closing pair. A course may show such text on purpose.

**When two trainers edit at once.** Each save names the draft version it started from. A save over a newer one is refused, and nothing is overwritten: *… saved this draft at …, after the version you opened. Nothing was overwritten. Reload the course to see their changes, then make yours again.* Copy what you changed, choose **Other Actions ▾ → Reload the course**, and make your changes again.

**Leaving with changes not saved.** **← Back to Courses** asks *Discard your changes?* first. **Reload the course** asks the same.

## Preview

**Preview** shows the course as a member sees it, in a pop-up, through the same reader the chapters use. Addresses and sign-ins are shown as words, such as "the Mentor sign-in", because the central system holds no chapter's values. With changes not saved, it asks first: **Save and continue**, **Use the saved draft** or **Cancel**.

**Other Actions ▾ → Revisions** lists every published revision, newest first: its number, how it was published (minor, significant, or *copied in from the repository*), when, by whom, who approved it, and its change. **Preview revision …** shows that revision.

## Pictures

A step may show one picture, under *You should see*.

1. In the step card, press **Add a picture**.
2. Choose a PNG or JPEG file of at most 2 MB. A larger file is refused at once: *Picture too large*.
3. Type the **Description**: what the picture shows. A screen reader says it, and *I need help* reads it. It is required.
4. Press **Save**. The picture belongs to the draft only from that save.

**Replace picture** and **Remove picture** change it later. Take every screenshot on the training system, never on a chapter's own system: it is the system the steps describe, and its records are made up. A picture is not checked against the screens, so when a screen changes, replace its pictures in the same revision.

## Review this draft

**Other Actions ▾ → Review this draft** asks Claude to read the saved draft, with the writing standard for steps and the course's guides, and to write notes beside the boxes it would change. The notes are advice; you decide what to change.

1. Save the draft. With changes not saved, the item offers **Save and continue** first.
2. Choose **Other Actions ▾ → Review this draft**, then press **Review the draft**.
3. Wait. A review takes up to a minute and a half.

The notes then stand under the heading *Claude's note* or *Claude's notes*, beside the course details, the introduction, a section, a step or a checkpoint. A line at the top of the course says which draft version was reviewed, when, for whom, Claude's summary and how many notes there are. After a later save, the line adds *The draft has been saved since, so a note may no longer apply*, and each note names the draft version it was made on. A review is never required: publishing never waits for one.

**What is sent.** The draft as you wrote it, with sign-ins and addresses as words, the writing standard and the guides you ticked. Every secret setting's value and every training sign-in's password on the central system are removed from what is sent, and from what comes back.

**The budget.** Each review costs money, counted against a monthly budget the central services administrator sets. When a review cannot run, the pop-up says why and nothing is sent:

- *Review this draft is turned off on this central system: its monthly budget is 0.*
- *Review this draft is not set up on this central system: it has no Anthropic API key.*
- *Review this draft has used this month's budget of $…. It works again on the first of the month, or sooner if a central services administrator raises the budget.*
- *This course, with its guides, is too long to review within the ceiling of $… for one review.* Tick fewer guides, or ask the administrator to raise the ceiling.

Every review is kept in the central system's History, which central services administrators read, with the draft version, the notes and the cost.

## Publishing

Press **Publish**. With changes not saved, it offers **Save and continue** first. The pop-up names the published revision and offers two kinds, each with the number it becomes:

- **Minor**: a correction or a clearer word. It goes live at once, and nobody is asked to take the course again. Under it the pop-up warns: *A change of the Onboarding choice since the published revision, or a first publish of an onboarding course, sends even a minor revision to Waiting for approval.*
- **Significant**: trainees should take the course again, or the course reaches 1.0. A course approver approves it first.

Write **The change, for the trainee**, in the trainee's words: a returning reminder shows it, and it becomes the course's change log row. You never type the revision number or the change log; the central system writes both.

Press **Publish**.

- **A minor revision** is published: *Revision … is published. Each chapter shows it after its next check-in.* Each chapter looks for a new revision every five minutes.
- **A minor revision that adds or removes steps** is held back once, with the steps named: *This minor revision adds or removes steps. A trainee who completed the course is not asked to take it again, so they never see the new steps. Publish it as a significant revision if they should.* Press **Publish anyway**, or **Cancel** and choose **Significant**.
- **A significant revision, a first 1.0, or a change of the onboarding choice** goes to *Waiting for approval*: *Revision … is waiting for a Course approver, because it is …. It goes live when one approves it.* A change of the onboarding choice waits even when you chose **Minor**.
- **A draft with a red check** is refused: *The draft is not ready to publish: N things need attention. Each is shown beside its box.* Fix each one, save, and publish again.

A course's first publish as **Minor** makes revision 0.1; for an onboarding course it waits for a course approver first. It then appears on every chapter's Training center marked *Draft*, records completions and reminds nobody. Publish it as **Significant** when it is ready for everyone: that makes 1.0, which waits for a course approver.

**Taking a request back.** While a revision waits, the draft is not edited. To change it, choose **Other Actions ▾ → Withdraw the request** and press **Withdraw the request**. The draft opens for editing again, and nothing is published.

## Retiring a course

A course is never deleted. A trainer asks for it to be retired, and a course approver decides.

1. Open the course and choose **Other Actions ▾ → Ask to retire the course**.
2. Write **Why the course should be retired**.
3. Press **Ask to retire**.

The course reads *Retirement asked* until a course approver decides. Once retired, it leaves every chapter's Training center at the chapter's next check-in. Completions and checkpoint answers already recorded in each chapter stay. A retirement cannot be asked while a revision is waiting; withdraw that request first.

## For course approvers

**Finding what waits.** On the **Courses** tab, use **Filter → Status** and tick *Waiting for approval* and *Retirement asked*. Open the course, then choose **Other Actions ▾ → Review for approval**. The approval screen opens.

**The approval screen** has **← Back to the course**, the course and the revision (or *retirement*), and three buttons: **Approve and publish** (for a retirement, **Approve the retirement**), **Return to the trainer** (for a retirement, **Keep the course**) and **Preview**, which shows the version waiting.

- **The request**: the revision, and whether it is significant; who asked and when; the change written for the trainee; and **Reviewed by Claude**, which reads *Yes, draft version …* with the number of notes, or *No: this version has not been reviewed.*
- **Claude's notes**, when the version was reviewed: the summary, then each note under the place it concerns.
- **What changed since revision …**: the number of steps added and removed, the course details that changed (old value → new value), then each changed section with its items marked *added*, *removed*, *changed* or *renumbered*, and the lines added and removed.

**Approving.** Press **Approve and publish** and confirm. Every chapter shows the revision after its next check-in; for a significant revision, trainees who completed the course are asked to take it again.

**Returning.** Press **Return to the trainer**, write the **Reason**, and press **Return to the trainer** in the pop-up. The draft opens for editing again, nothing is published, and the trainer sees your reason on the course.

**A retirement.** **Approve the retirement** retires the course. **Keep the course**, with a reason, leaves it published and tells the trainer who asked why.

**Who may decide.** The central system refuses, in words, a course approver who saved the draft since its last publish (*You saved this draft since it was last published, so another Course approver must decide it.*), and one who asked for the retirement. Holding the Administrator role alone approves nothing.

## For the central services administrator

Four settings in the central system's **System Settings**, on the Settings tab, under Features, and one under Integrations:

- *Central services — courses*: the Courses tab, the two roles, and the courses offered to chapters. Off, chapters keep serving the courses their release carries, and the two roles are neither offered nor in force.
- *Central services — course review monthly budget*: what *Review this draft* may spend in a calendar month. 0, the default, turns it off.
- *Central services — course review cost ceiling*: what one review may cost at most (default $1.00).
- *Central services — course review model*: the Claude model that reviews (default `claude-opus-5-5`).
- *Anthropic API key* (Integrations): the central system's own key, which the review uses.

Every action on a course, each review included, is in the central system's **History**, category *Courses*.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-19-26 02:41 | Claude (Claude Code, helper 145-course-editor) | Publishing: the Minor choice's warning, shown in the pop-up, that a change of the Onboarding choice, or a first publish of an onboarding course, sends even a minor revision to Waiting for approval; the first-publish paragraph says the same. Doug, 12-19-26: "Build 145 now!!!" |
| 0.1 | 12-19-26 02:38 | Claude (Claude Code, helper 145-course-editor) | First version (topic 145, task 8), written from the built editor, approval screen and review. Draft for Doug's review. |
