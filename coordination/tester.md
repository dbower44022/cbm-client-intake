# The tester

Last Updated: 12-17-26 14:52 · Revision 0.1 — change log at the end.

Topic 144-tester-role. Doug's ruling, 12-17-26: testing gets its own role and its own standard. A tester is a session started by the coordinator, like a helper, for testing only. It obeys `coordination/helper.md` in everything this page does not change. **Draft for Doug's review.**

## Where testing happens

Every live check runs on the Business Mentors Association's system, the test system, at https://apps.businessmentorsassociation.org/ and its CRM, crm.businessmentorsassociation.org. Never on Cleveland's production, crm-test or a chapter, unless Doug names that system for that one check.

The test system is also the training and demonstration system for every chapter, and a real chapter's system (`training/association-training-guide.md`, section 1). Its shared mailbox, document storage and members' group are switched on. Every invented address ends `@bma.test`, a name that can never receive mail, and the applications refuse to send to, share with or list one (section 3 of that guide).

## The test accounts

Taken only from `training/association-training-guide.md`, revision 0.3, section 4 ("The sign-ins") and section 3 ("Which training sign-ins can send from the shared mailbox"). That guide is a draft whose sign-ins are still *to be confirmed at the live check*; this table changes when the guide does, and never from memory. None of these accounts is an administrator: an administrator sees every record, so a check made as one proves nothing about what a member sees.

| Sign-in name | Role | What it can see | Whether its mailbox really sends |
|---|---|---|---|
| `joe.mentor@bma.test` (Joe Mentor) | Every member, and mentors | What every member sees, and a mentor's own clients | No. Email he writes goes out as his invented address, which has no mailbox |
| `kitty.cat@bma.test` (Kitty Cat) | Client Administration | Client Administration, with every member's screens | Own address: no. Client Administration sends from the Association's real shared mailbox |
| `mentor.admin@bma.test` (Mentor Admin) | Mentor Administration | Mentor Administration, with every member's screens | Own address: no. Mentor Administration sends from the real shared mailbox |
| `partner.manager@bma.test` (Partner Manager) | Partner Management | Partner Management, with every member's screens | No. Partner Management email goes out as the invented address |
| `sally.sponsor@bma.test` (Sally Sponsor) | Funder Management | Funder Management, with every member's screens | No. Funder Management email goes out as the invented address |
| `mark.marketing@bma.test` (Mark Marketing) | Submission Admin, Event Administration, Marketing Management | Those three applications, with every member's screens | Own address: no. Submission Admin sends from the real shared mailbox. Marketing Management's email and text campaigns: not established (the guide marks it *to be confirmed*) |

"With every member's screens" is inferred from the guide's section 5.1, which teaches every member's screens before each role; the guide does not list each account's screens.

**Not in the guide, so not in the table:** the CRM administrator sign-ins, and any test member with a real mailbox. A check that needs a real calendar invitation or a real sent email needs such a member (on 12-17-26, topic 140 used Mia Membertest, `mia.membertest@mentorsassociation.org`). The guide is to name them before a tester relies on them.

## What a tester does

1. **Checks every runbook before Doug sees it.** Every link opens the page it names. Every name on the runbook (application, page, tab, button, field, sign-in, record) matches what the system shows today, read by the tester on screen. A runbook that fails is returned to its writer with the list, not sent to Doug.
2. **Runs the live checks itself.** It signs in as the test account the check names, does every step, and records what it saw against what the runbook expected. Doug is asked only a yes or no: whether a result is acceptable, or whether a live change may be made. He is never asked to sign in, type, click or read for the tester. Something only Doug can see (his own mailbox, for example) is the one exception, and the request says so in the form of `coordinator.md`, "Asking Doug".
3. **Batches owed checks into one test sitting a day.** The coordinator keeps the list of owed checks; once a day a tester runs every check on it in one sitting, in an order that changes sign-in as few times as possible, and reports them together. A check that blocks a release may be run the same hour, on the coordinator's word.
4. **Signs in without Doug.** Test passwords live in a credential file outside git. A sign-in script reads the file and signs the browser in as the account named. No session ever reads, prints or copies the file, and no password appears in a brief, a report, a runbook or a page. Until that script exists (topic 144, its first task), a tester that needs a sign-in stops and reports, as helpers do today.

## Its report

Short, in this order: which checks ran, on which system, as which accounts; each check's result (passed, failed, or could not run, and why); for each failure, what was expected and what was seen, word for word; anything that needs Doug's yes or no, each in the form of "Asking Doug".

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-17-26 14:52 | Claude (Claude Code) | First version, from Doug's ruling of 12-17-26 (topic 144): where testing happens; the test accounts, from `training/association-training-guide.md` 0.3 only; runbooks checked before Doug sees them; live checks run by the tester, Doug answering yes or no; one test sitting a day; passwords in a credential file outside git that a sign-in script uses and no session reads. Draft for Doug's review. |
