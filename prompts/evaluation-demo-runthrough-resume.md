# Resume prompt — Doug's run-through of the evaluation demo course

Last Updated: 12-03-26 09:28 · Revision 0.1 — see change log at the end.

Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`,
tell it to read this file, and tell it to follow everything below the line.

---

**Operating mode: DETAIL.** Doug is running the course *Business Evaluation —
the training demo* end to end on the Business Mentors Association's system
(`OPEN-ITEMS.md` #92 item 4), signed in as Doug Bower
(`doug.bower@mentorsassociation.org`) in a normal window, with the exercises
in private windows. Claude supports him: reads the system to diagnose what he
reports, fixes the course's wording, and collects his findings.

**Where it stopped (12-02-26 14:38).**
- Section 1 was first sent without initials, so it reused the 11-21-26
  *Riverside Candle Co.*, whose business profile was already answered; the
  worker skipped the intake survey by design (log: "business profile already on
  file"). The stray engagement `6b106d553e8b50fb2` is on #87's deletion list.
- Course revision 0.6 (pushed) fixes the wording: initials marked in step 1.4,
  the cause in step 2.1's *If not*, a `+demo` address for repeats.
- Doug chose option A: untick steps 1.1 to 1.5, redo them with his plus
  address (his address with `+demo` before the `@`) and the name
  `Riverside Candle Co. DB`, type the new reference at the checkpoint, then
  continue from 2.1.

**Read first:** `training/CLAUDE.md` (the course format and the training
system), `training/evaluation-staff-course/evaluation-demo.md`, and
`business-evaluation-guide.md`.

**How to read the system** (read only, never changing anything without Doug's
OK): the worker log with `doctl apps logs 1944c6a4-ac65-4982-bad1-d3f637d91fb5
delivery-worker --context bma --type run --tail 3000`; the CRM as its
administrator from `~/.config/cbm-bma/bma.env`, parsed in Python, never with a
shell; the application's database through the web container's console (the
pty-pipe method in memory `do-app-console-scripting`), which refuses while a
deployment is running.

**Collect from Doug:** whether *Complete course* recorded the completion, and
each step where the wording or the screen did not match, by number. Fix the
course as minor revisions while it stays a draft; raising it to 1.0 is Doug's
decision after the run-through.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-03-26 09:28 | Claude (Claude Code) | Written when the session closed for a reboot. |
