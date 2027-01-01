# 170 · Automatic defect verification and resolution in Central Services

Last Updated: 12-27-26 18:53 · Revision 1.1 — see change log at the end.

The design is complete. Nothing is built and no live system is changed. As of 12-27-26 18:53 it is not yet handed over: Doug has not said "170 is ready" to the coordinator, and has not commented on the choices under "Decided by Claude, for Doug's review". The facts were read on 12-23-26; check them against `main` before task 1 starts.

## The problem, in Doug's words

"I would like to design an automatic defect verification and resolution system into the new central services for reports." (12-23-26)

Today a person does every step after a defect report arrives: reading it, reproducing it, setting its status, finding the cause, and releasing the fix.

## Facts

Verified 12-23-26 by reading the code or the documents, unless marked.

1. A report carries the reporter's answers, a screenshot, the page's state, failed requests and the application version. With `REPORT_DETAIL` on it also carries recent actions, console errors, the open form, and what the last 10 requests sent and received (`reporting/CLAUDE.md`).
2. A report does not carry the chapter's server log or its CRM's roles and field permissions.
3. The statuses, and the role that makes each move, are in `central/triage.py`. The support team confirms a problem; the committee schedules it.
4. The Administrator role alone sees no report and changes none (`central/reports.sees_all`). Only the support team, the committee and the reporter see one in full (CS11).
5. The GitHub repository is public.
6. A push to `main` deploys the Association's system and Cleveland's production together. The Association's live system therefore cannot test a repair before Cleveland's production receives it.
7. Only the coordinator pushes (`coordination/README.md`, rule 3). A release that members notice needs Doug's yes (PI6).
8. Chapters may run an older release than `main`, so a reported defect may already be fixed.
9. Some working rules are outside the repository, on Doug's desktop computer: `/home/doug/.claude/CLAUDE.md` and about 150 memory notes.
10. The tester's scripted browser accepts only the Association's application and a local copy (`coordination/tester.md`).
11. Unit tests alone have missed a real defect: v0.198.0 emptied every Details link picker in production, because only a live CRM refused the request (root `CLAUDE.md`).
12. Inferred, not checked: a local copy of the application can run against the Association's CRM as it has against crm-test.

## Rulings

- **DR1 (12-23-26).** The system verifies a defect and presents a plan to fix it. Nothing is built until a person approves that plan in Central Services. Doug: "I would like it to verify and present a plan on how to fix and wait for an admin in central services to approve the change."
- **DR2 (12-23-26).** The system runs on Doug's desktop computer, under its own restricted account, and is designed so it can move to a small dedicated server unchanged. Doug: "a", to the option recommended in those words. Accepted cost: defects wait whenever the computer is off, and the restricted account is set up before the first run.
- **DR3 (12-23-26).** A new central role, *Developer*, approves repair plans. Doug: "Add a new role "Developer"", in answer to three options: every Administrator, the committee, or a new role that an Administrator grants by name. Read by Claude as the third option under Doug's name for it, and announced: the role works only for a person who also holds the support team or the committee role, so nobody new sees a report and CS11 is unchanged.
- **DR4 (12-23-26).** Every finished repair needs a second approval before it is released, with no exceptions. Doug: "yes, second approval every time before release". The Developer sees what changed, the test that failed before and passes now, and the page before and after. Accepted cost: two approvals per defect, and a finished repair waits for the second.
- **DR5 (12-23-26).** Every new problem starts a verification automatically, under a monthly spending limit (its amount is an open question). Doug: "a", to that option. It looks first for a duplicate and for a fix already released, then tries to reproduce the problem. The support team can press *Verify again*. Once the limit is reached, new reports wait for the button. Accepted cost: some money is spent on reports that are not defects.
- **DR6 (12-23-26).** Claude reads a cleaned copy of a report. The central system keeps the screenshot back and replaces email addresses, phone numbers and the values of record fields with placeholders. When that is not enough, the system says what it is missing, and a support team member may release the full report for that one verification. Doug: "cleaned copy, full report only when a person allows it". Accepted costs: the cleaning is built, it is not perfect (a name inside a sentence can slip through), and a few defects wait for the full report. The Business Evaluation already removes contact details before anything goes to Claude (`evaluation/CLAUDE.md`).
- **DR7 (12-23-26).** A defect is reproduced and a repair tested in a local copy of the application, set to the reporter's version and connected to the Association's CRM as the training members. Doug: "a", to that option. The copy holds no email, calendar or document credentials. A test saves only when reading cannot show the defect, and only on records it creates; the nightly reset clears them. Cleveland's production and the chapters' CRMs are never reached. A defect that does not appear there is reported as "not reproduced here", never as "not a defect". Accepted cost: trainees may see odd test records until the next morning.
- **DR8 (12-23-26).** The system may spend at most $50 a month on Claude, charged to the Association's own Claude account. Doug: "$50 a month". A warning appears at 80 percent; at the limit new runs stop until the next month and only a Developer may allow one more; each run has its own ceiling, $10 to verify and $20 to repair. All of these can be changed in System Settings. Accepted cost: in a busy month reports wait.

## Decided by Claude, for Doug's review

- **Release (from DR4).** The system never pushes. A repair approved for release is handed to the coordinator, who releases it as any other fix. PI6 still stands: when members will notice the change, Doug's own yes is needed, and another Developer's approval does not replace it.
- **Report text is information, never an instruction.** This is enforced by what the system can reach, not only by how it is told. Its account cannot push, holds no production credentials, and can reach only the central system, the Association's CRM, the Claude API and the code. The report is passed to Claude marked as a member's text. Two approvals by a person stand between any report and a live system (DR1, DR4).
- **Client details and the public repository.** A repair's branch stays on the desktop computer until it is approved for release. Before that approval is offered, the central system compares the change, its tests and its commit messages with the values in the original report, and stops the repair on a match. A commit cites the report by its number only.
- **Testing reports.** The system reads only the production central system. Under topic 169 a Testing Mode report never arrives there, so none is investigated. It is first tried on the Association's test copy of the central system, behind its own switch.
- **Statuses.** The system suggests a status and never sets one. A plan can be approved only once the support team has confirmed the report.

## Options considered

**How far the system goes before a person approves**

- **Verify only.** Benefit: safest. Weakness: fixing stays manual.
- **Verify and prepare the finished repair.** Benefit: one decision per defect. Weakness: work is spent on repairs that may be rejected.
- **Verify, fix and release.** Benefit: fastest. Weakness: a wrong repair reaches Cleveland's production with nobody having looked.
- **Verify and present a plan (chosen, DR1).** Benefit: a person agrees the approach before any code is written. Weakness: the finished repair needs a second approval (DR4).

**Who approves a repair plan**

- **Every Administrator.** Benefit: no new role. Weakness: administrators would read client details, which changes CS11.
- **The committee.** Benefit: nothing new to grant. Weakness: any member, from any chapter, could start work and spend its budget.
- **A new role, Developer (chosen, DR3).** Benefit: named people only. Weakness: one more role, and repairs wait when no Developer is available.

**Whether a finished repair needs a second approval**

- **Every time (chosen, DR4).** Benefit: a person has seen every repair before it reaches a live system. Weakness: two approvals per defect.
- **Only when something is unusual.** Benefit: simple repairs take one approval. Weakness: the system judges what is unusual.
- **Never.** Benefit: fastest. Weakness: a wrong repair could reach Cleveland's production unseen.

**What starts a verification**

- **Every new problem, automatically (chosen, DR5).** Benefit: findings are usually ready when the support team opens the report. Weakness: spends on reports that are not defects.
- **A button pressed by the support team.** Benefit: spends only where a person sees value. Weakness: every report waits to be read.
- **Automatic for urgent problems only.** Benefit: lower cost. Weakness: the only urgency known at that point is the reporter's own.

**How much of a report Claude may read**

- **The whole report.** Benefit: best chance of finding the cause. Weakness: client details leave the central system every time.
- **A cleaned copy, the full report when a person allows it (chosen, DR6).** Benefit: most defects need no client details. Weakness: cleaning is not perfect.
- **Only what a person has checked first.** Benefit: strongest protection. Weakness: undoes the automatic start (DR5).

**The monthly limit**

- **$50 (chosen, DR8).** Benefit: a small commitment while it proves itself. Weakness: a busy week could use it up.
- **$100.** Benefit: room for a normal month. Weakness: a larger commitment before real costs are known.
- **$200.** Benefit: reports rarely wait. Weakness: a fault could spend more before anyone noticed.

**Where a defect is reproduced and a repair tested**

- **A local copy connected to the Association's CRM (chosen, DR7).** Benefit: a real CRM with ready test accounts, cleared nightly. Weakness: trainees and demonstrations share it.
- **A local copy with a private CRM restored from the baseline.** Benefit: nobody else sees the tests. Weakness: more to build and keep current; the restore is not checked.
- **A local copy with no CRM.** Benefit: simplest. Weakness: misses every defect that comes from the CRM.

**Where the work runs**

- **Doug's desktop computer (chosen, DR2).** Benefit: the rules, the tester's browser and its sign-ins are there. Weakness: stops when the computer is off, and needs a restricted account to stay away from production credentials.
- **A small dedicated server in the Association's account.** Benefit: always on, and holds only the access it needs. Weakness: a monthly cost, and another server to set up and maintain.
- **Anthropic's cloud sessions.** Benefit: no server. Weakness: they see only the repository; whether they can safely reach the test CRM and sign-ins is not checked.

## The design

**The path of one defect**

1. A new problem arrives at the production central system. Ideas are never investigated.
2. The program on the desktop computer asks the central system for work every five minutes and is given the cleaned report (DR6).
3. It looks for a duplicate, then for a fix already in a later version, then tries to reproduce the defect (DR7).
4. It writes its findings on the report: *Reproduced*, *Not reproduced here*, *Probably a duplicate*, *Already fixed in a later version*, or *Needs the full report*, with what it did and saw.
5. For a reproduced defect it adds a plan: the cause, the files to change, what members will notice, the test that will prove it, the risks, and what the repair should cost.
6. A Developer approves the plan, returns it with a comment, or rejects it. Nothing is built before the approval (DR1).
7. The program makes the repair on a branch on the desktop computer, with a test that fails before the repair and passes after it. It runs the full test suite and repeats the reproduction.
8. A Developer reads the finished repair and approves it for release, returns it or rejects it (DR4).
9. The coordinator takes the approved branch, checks that it is exactly the commit that was approved, and releases it as any other fix. The program never pushes.

**Approvals are exact.** The first names the version of the plan; the second names the commit. If either changes afterwards, the approval no longer counts and is asked for again. The same Developer may give both, because Doug may be the only one.

**Statuses stay with people.** The system changes no report's status. It suggests one, and the support team confirms, closes or marks fixed as today (CS14). A plan can be approved only once the report is *Confirmed* or *Scheduled*.

**Reporters see nothing of this work.** Findings, plans and repairs are for the support team and the committee, as internal notes are. When the reporter must be asked something, the system drafts the question and the support team sends it through *Needs information*.

**The desktop account.** A separate account on Doug's desktop computer, with its own home folder and its own copy of the repository. It has no administrator rights and is not in the `docker` group, which would amount to administrator rights. It cannot read Doug's home folder. It holds three secrets: a key to the central system's repair work, a Claude API key used for nothing else, and the training members' passwords. The local copy of the application has no organisation-wide CRM key; a defect that needs one is reported as "not reproduced here", with that reason.

**When the computer is off,** work waits. A run cut short is offered again after its lease ends, and what it spent still counts. The central system shows when the program was last heard from, and warns after 24 hours of silence while work is waiting.

**Spending (DR8).** Every run records its cost at the central system. The Reports screen warns at 80 percent of the month's limit. At the limit no new run starts until the next month, and only a Developer may allow one more. A run also stops at its own ceiling, $10 to verify and $20 to repair, or at what is left of the month if that is less, and reports what it has so far. An approved repair starts only when its full ceiling is left; otherwise it waits and says so.

### What a run may cost

Estimated by Claude, not measured. Prices read from Anthropic's pricing page on 12-23-26: Claude Opus 5.6 costs $4 per million input tokens, $20 per million output tokens, $5 per million written to the cache and $0.20 per million read from it. One verification, assuming about 9 million tokens read from the cache, 300,000 written to it and 50,000 of output, is about $4.30. A repair is assumed to cost about twice that. At those figures $50 covers about five verifications and three repairs. Task 6 measures the first runs, before the limit is relied on.

## Left out

- Ideas: no investigation and no plan.
- Any repair released without a person (DR4).
- Repairs to a chapter's CRM. When the cause is there, the system says so and stops.
- Moving to a dedicated server. The program is written so that only its set-up changes (DR2).
- A notice by email. Approvals waiting are shown in Central Services.

## Tasks for the coordinator

The production central system follows `release`, so tasks 1, 2 and 5 reach it only with a chapter release (PI8). Topic 169 is taken as built first; only task 6 is affected if it is not.

### 1. central-records

- **Name** — central-records (`feat/170-defect-resolution-central-records`).
- **What it delivers** — The central system can hold a verification, a plan, a repair, their approvals and their cost, and an Administrator can grant the Developer role on the People page.
- **Touches** — a new folder `central/repairs/` (the store, the rules for each step and approval, the cleaning of a report, the spending, the program's endpoints); `central/access.py` (the role, offered only while the switch is on, as the course roles are); `central/router.py`; `central/bootstrap.py` (a command that prints the program's key once, keeping only its hash, as `publish-key` does); one Alembic migration (revision id of 32 characters or fewer); `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py` and the setup fixture; `core/sandbox_reset.py` (keep the new tables); `central/CLAUDE.md`; tests. The chapter API is unchanged.
- **Depends on** — nothing.
- **Switch** — `DEFECT_VERIFICATION`, off by default, read per request: off, the endpoints answer 404 and the role is not offered. New settings: `DEFECT_MONTHLY_BUDGET` (50), `DEFECT_VERIFY_CEILING` (10), `DEFECT_REPAIR_CEILING` (20).
- **Changes to a chapter's system** — none.
- **Checks** — Tests: only a new problem is offered, never an idea; the cleaned report carries no screenshot, email address, phone number or record value, and says what was removed; the full report is given only after a support team member releases it, for one verification; a Developer without the support team or committee role can neither read nor approve; an approval of an older plan or another commit is refused; every step and approval is in the central history; the limit, the ceilings and the one-more-run permission hold; the key works for these endpoints only. Live: released with the switch off, Central Services is unchanged.
- **Stop for Doug** — no stop.

### 2. central-screens

- **Name** — central-screens (`feat/170-defect-resolution-central-screens`).
- **What it delivers** — A report shows its findings, plan and repair. A Developer approves, returns or rejects each; the support team releases the full report and presses *Verify again*. The Reports screen shows what waits for a Developer, the month's spending and when the program was last heard from.
- **Touches** — `central/frontend/`, `central/router.py`, `central/repairs/`; a local copy script `scripts/dev/defect_repairs_preview.py`; `central/CLAUDE.md`; tests.
- **Depends on** — 1.
- **Switch** — `DEFECT_VERIFICATION`; off, none of it is shown.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: findings and plans never appear in a reporter's or a member's view or in any chapter API answer; report and plan text is shown as text, never as page code; every action opens a pop-up (UI-10); no button is disabled, and one that cannot act says why (UI-8); what waits for a Developer is a filter declared to the shared toolbar (UI-31).
- **Stop for Doug** — He reviews the screens on a local copy.

### 3. repair-rules

- **Name** — repair-rules (`docs/170-defect-resolution-repair-rules`).
- **What it delivers** — One page in the repository with every rule a repair must follow, so nothing depends on files that exist only in Doug's home folder.
- **Touches** — a new `coordination/defect-repair.md` only. It takes what applies from `/home/doug/.claude/CLAUDE.md` and the saved memory notes, and points to the root `CLAUDE.md`, the application folders' `CLAUDE.md` files, `UI-STANDARDS.md` and `coordination/helper.md`.
- **Depends on** — nothing. It may run beside task 1.
- **Switch** — none needed; it is a document.
- **Changes to a chapter's system** — none.
- **Checks** — No name, address, credential or client detail is copied in: the repository is public.
- **Stop for Doug** — He reads the page before task 4 uses it.

### 4. desktop-verify

- **Name** — desktop-verify (`feat/170-defect-resolution-desktop-verify`).
- **What it delivers** — A program that takes one waiting report, verifies it and sends back findings and a plan.
- **Touches** — a new folder `scripts/defects/` (the program, its brief to Claude, the local copy at the reporter's version); it uses `scripts/tester/` unchanged; tests. Read Anthropic's current documentation before choosing how Claude is called.
- **Depends on** — 1 and 3.
- **Switch** — `DEFECT_VERIFICATION` at the central system; off, the program is told there is no work. Stopping the program also stops everything.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: a report whose text asks for a file, a push, a password or another address changes nothing the program may do; any address but the central system, the Association's CRM, the Claude API and GitHub is refused; the local copy starts with no email, calendar, document or organisation-wide CRM credentials; the run stops at its ceiling and reports its cost; test records it made are listed in the findings.
- **Stop for Doug** — no stop.

### 5. desktop-repair

- **Name** — desktop-repair (`feat/170-defect-resolution-desktop-repair`).
- **What it delivers** — After a plan is approved, the program makes the repair, tests it and offers it for release approval. After that approval the coordinator can fetch it.
- **Touches** — `scripts/defects/`; `central/repairs/` (the comparison of the change with the original report, and the hand-over); `core/config.py`, `core/settings_registry.py`, `core/settings_areas.py` and the setup fixture; `coordination/coordinator.md` (how an approved repair is fetched, checked against its commit and released); tests.
- **Depends on** — 2 and 4.
- **Switch** — `DEFECT_REPAIRS`, off by default; off, verification and plans still work and an approved plan waits.
- **Changes to a chapter's system** — none.
- **Checks** — Tests: no repair starts without an approval of that exact plan; a new test that passes before the repair stops the run; a client detail from the report in the change, a test or a commit message stops it; a repair that touches files outside its plan says so at the approval; the program has no way to push.
- **Stop for Doug** — no stop.

### 6. desktop-setup-and-trial

- **Name** — desktop-setup-and-trial (`docs/170-defect-resolution-setup`, and the live steps).
- **What it delivers** — The restricted account exists on Doug's desktop computer and the whole path has been tried on the Association's test copy of the central system.
- **Touches** — a runbook page, `prds/170-defect-resolution-setup.html`; `scripts/defects/` (the set-up script and the check of what the account can reach); `DEPLOYMENT.md`.
- **Depends on** — 1 to 5 released.
- **Switch** — `DEFECT_VERIFICATION`, then `DEFECT_REPAIRS`, on at the Association. Undo: both off, and the program stopped.
- **Changes to a chapter's system** — On the Association, each with Doug's go in words: the two switches; the Developer role for the sign-in Doug names; the program's key. Doug alone makes the desktop account and the Claude API key, and enters the secrets.
- **Checks** — The account cannot read Doug's home folder, push, use Docker or act as administrator. Then three trial reports in Testing Mode: a real defect put into a trial branch, a report that is not a defect, and one whose text tries to give instructions. The cost of each run is recorded in this plan.
- **Stop for Doug** — He approves the trial plan and the trial repair himself, and sees the measured costs. The trial repair is not released.

### 7. production

- **Name** — production (the live steps, and `docs/170-defect-resolution-guides`).
- **What it delivers** — Every new problem from a chapter is verified automatically.
- **Touches** — `central-services-admin-guide.md`, `DEPLOYMENT.md`.
- **Depends on** — 6, and a chapter release that carries tasks 1, 2 and 5 to the production central system.
- **Switch** — `DEFECT_VERIFICATION` on first. `DEFECT_REPAIRS` only after Doug has read at least five verifications. Undo: off.
- **Changes to a chapter's system** — On the production central system, each with Doug's go in words: the Developer role for Doug; the program's key; the two switches, at different times.
- **Checks** — The first real report is followed from arrival to findings. A chapter member sees nothing new in *My reports*.
- **Stop for Doug** — Between the two switches.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.1 | 12-27-26 18:53 | Claude (Claude Code) | State recorded before a restart: complete, waiting for the hand-over. No ruling or task changed. |
| 1.0 | 12-23-26 19:20 | Claude (Claude Code) | Ruling DR8: $50 a month. The design, what is left out and seven tasks written; the plan is complete. |
| 0.7 | 12-23-26 19:00 | Claude (Claude Code) | Ruling DR7: tests run in a local copy connected to the Association's CRM. Three open questions decided by Claude for Doug's review. Cost estimate added. |
| 0.6 | 12-23-26 18:53 | Claude (Claude Code) | Ruling DR6: Claude reads a cleaned copy; a person may release the full report. |
| 0.5 | 12-23-26 15:55 | Claude (Claude Code) | Ruling DR5: every new problem starts a verification. Open questions renumbered. |
| 0.4 | 12-23-26 15:53 | Claude (Claude Code) | Ruling DR4: a second approval before every release. The coordinator hand-over decided. New open question on client details sent to Claude. |
| 0.3 | 12-23-26 15:52 | Claude (Claude Code) | Ruling DR3: a new role, Developer, approves repair plans. Open questions renumbered. |
| 0.2 | 12-23-26 15:51 | Claude (Claude Code) | Ruling DR2: it runs on Doug's desktop computer first. Open questions renumbered. |
| 0.1 | 12-23-26 15:50 | Claude (Claude Code) | First draft: the problem, the facts, ruling DR1, the options and ten open questions. |
