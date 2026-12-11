# UI standards build — choices for the final review

Last Updated: 12-10-26 23:35 · Revision 0.8 — change log at the end.

Doug ruled on 12-10-26 that every phase of `prds/ui-standards-build-plan.md` is built before one final review. Every choice he would have made at a stop is made here as a draft. The review goes through this list first. Each entry names the rule, the choice, and where it shows.

## Phase 1 — the look (`UI_LOOK`, v0.426.0 to v0.426.2)

1. **Second buttons are pale navy `#D6E1EE` with navy text,** the same colour as the panel band; inside the band they are white (UI-6, UI-20). Shows: every page.
2. **Compact means 32 pixels high with 13-pixel text,** for buttons in table cells, panel bodies and rows, panel heads, and every quiet button (UI-20). Shows: the home page's Collapse and Hide, Show N more, grid row buttons.
3. **The training reminder is a pale navy line `#EEF3F9`** with white compact buttons (UI-19). Shows: under the header of any application with a due course.
4. **"Only gold for the main action" is not applied yet**: it needs each screen's main action named, so it comes with that screen's conversion (phase 6).

## Phase 2 — pop-ups and messages (`UI_POPUPS`, v0.427.0)

5. **Page messages reach pop-ups through a bridge, not by editing each page.** Any message a page writes into an alert region, a `.form-error`, or a class naming an error, outside a pop-up, opens as a compact message pop-up titled "Message" (corrected 12-10-26: the code always said "Message", and Doug ruled it stays, page audit question 1), and the page's copy is hidden (UI-18). Shows: every page, for example a failed save or a refused assignment.
6. **Messages already inside an application's own pop-ups stay where they are,** in that pop-up (UI-18's "message in the pop-up's foot"). The bridge recognises an application's own pop-up by a `dialog` element, `role="dialog"`, `aria-modal`, or a class naming an overlay, modal or dialog.
7. **Status lines ("Saved.", "Loading…") are not moved yet.** The bridge cannot tell a plain success from a warning, so success-on-the-button comes with each screen's conversion (phase 6).
8. **Applications' own pop-ups keep their present look and button order until their screen is converted** (phase 6); new pop-ups use the shared one.
9. **"Keep editing" is the grey, rightmost way back** in the "Discard your changes?" question.
10. **Danger actions are red** (`#9B1C1C`) and Enter never runs them.

## Phase 3 — the header, the menu and Help (`UI_HEADER`, v0.428.0)

11. **The avatar is the member's initials in a navy circle,** amber for a training sign-in; the profile photo comes with My Settings (phase 8).
12. **The application's Training button moves into the menu** as "Training for this application"; the Training Center itself is in Help.
13. **The page's own header is folded away piece by piece:** its title, subtitle, "Signed in as" corner, Sign out, Home and Training slot. Controls left in it (search boxes, tabs) stay where they were.
14. **The home page keeps its own bar** (its application links and Directories), with the shared menu under the member's name.
15. **Help's "Ask a question" and "Tell us" sections say what to do until phase 8** builds the assistant and the two forms.
16. **What's new starts with three items** about the UI standards, kept in `frontend/shared/whats-new.json`.
17. **The sign-in is renewed every 10 minutes** while the page has been used in the last 8 hours.
18. **Superseded 12-10-26 by Doug's standard (UI-30 revision 0.24):** applications open in their own tab from the home page; inside an application, pages open in the same tab with ← Back to …; engagement records open in their own tab with Close.

## Phase 4 — grids, copying and formats (`UI_GRIDS`, v0.429.0)

19. **Search, selection and whole-list loading are opt-in per grid,** switched on as each screen is converted (phase 6). With the switch alone, every grid gains its count, member memory and keyboard.
20. **A grid sorted on the server shows no count** until it loads its whole list (phase 6), rather than a count of one page.
21. **The member's grid memory replaces the browser's** when both exist; the browser copy stays as the fallback without a database.
22. **Copying treats any text outside forms and grids as data,** so a double-click on a sentence copies the sentence; a page can exempt an element with `data-cbm-nocopy`.
23. **Labels are recognised by their markup** (`dt`, and class names ending `-l`, `__label`, `__lab`, `__q`, `-label`, `__key`); a screen whose labels use other names gets them as it is converted.
24. **A section copy takes every label and value in the panel,** or, in Client Management's fact cards, under that heading.
25. **The date-format choice is stored now** (`ui.dateFormat`); the My Settings control that sets it comes in phase 8. Until then everyone sees Dec 9, 2026.
26. **Screens keep their own date formatting until converted** (phase 6); `CBMFormat` is ready for them.

## Phase 5 — the pilot, the Company record (`UI_PILOT`, v0.430.0)

27. **The Company View screen's arrangement and markings** are in `directory/CLAUDE.md`: Phone, Website, Address, Company type, Industry sector and the bookkeeping are *Always shown*; everything else is *Shown when filled*. The status chip is Client status; the key facts are Company type, Industry sector and Business stage.
28. **Left out:** shippingAddress (the billing address is the mailing address), type, sicCode, teams, assignedUsers.
29. **The status chip's colour** comes from its words: Active green; at risk, overdue, declined or lost red; on hold, pending, waiting, new or assigned amber; anything else navy.
30. **Drafts are kept in the member-preferences table** as `draft.<kind>.<id>`, so no new table: 32 KB each at most, gone after 30 days.
31. **The drafts reminder needs the header switch** (it is drawn by the header); with only the pilot on, drafts show in the Edit pop-up and on the View screen.
32. **The Edit pop-up's groups** follow the View screen's, with the company's name first in its own group.
33. **The address is edited as five boxes** (street, city, state, ZIP code, country) with the paste-parser.
34. **Only the Details label and the tab in the address are done for UI-36 on the pilot;** counts on tabs and More come with phase 6.

## Phase 7 — course pages and screen text (`UI_COURSES`, v0.431.0)

35. **Actions are split automatically** at sentence ends and ", then"; an action joined by "and" ("paste the address and press Enter") stays one line until its course is rewritten.
36. **The wording fixes apply without a switch,** because they change words, not behaviour: for example "could not be read just now" now reads "could not be read".
37. **The birthday greeting** keeps its fireworks but loses its exclamation marks ("Wish Ada Lovelace a happy birthday.").
38. **The public forms' "Thank you!"** became "Thank you.".
39. **Setup for the trainer and the administrator** moved into a folded *For the trainer* section in seven courses; the full plain-language rewrite of each course is owed, hardest first.
40. **Standalone runbook pages take the new step layout at once,** since they have no switch.
41. **Before you start folds** once any step in the course is ticked.

## Phase 8 — Help completed (`UI_HELP`, v0.432.0)

42. **The assistant answers from the members' user guides only,** not from the CRM or the member's records: it cannot see or change anything. A question the guides do not answer gets "ask a staff administrator".
43. **Its budget is the training help's monthly budget setting,** kept as one figure for the whole chapter; the course pages' "I need help" keeps its own agent.
44. **D2 changed: Report a defect and Request an enhancement are emailed to the alert address,** not queued in Submission Admin. A queue there would need its own kind of row, because an approved row is delivered through a form's orchestrator. Confirm or choose the queue at the review.
45. **The date format lives in My Settings and shows only with UI_HELP on;** CBMFormat (UI_GRIDS) reads it.
46. **My Settings' user profile** stays as it is: it already holds the member's own details; the avatar photo is not built.

## Decisions drafted

- **D2 — Report a defect and Request an enhancement** are emailed to the alert address (choice 44), not queued in Submission Admin as first drafted.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.8 | 12-10-26 23:35 | Claude (Claude Code) | Choice 5: the bridge's pop-up title corrected to "Message" (Doug, 12-10-26, page audit question 1). |
| 0.7 | 12-10-26 04:00 | Claude (Claude Code) | Phase 8's choices (42 to 46); D2 changed to email. |
| 0.6 | 12-10-26 03:56 | Claude (Claude Code) | Phase 7's choices (35 to 41). |
| 0.5 | 12-10-26 03:50 | Claude (Claude Code) | Phase 5's choices (27 to 34). |
| 0.4 | 12-10-26 03:43 | Claude (Claude Code) | Phase 4's choices (19 to 26). |
| 0.3 | 12-10-26 03:37 | Claude (Claude Code) | Phase 3's choices (11 to 18). |
| 0.2 | 12-10-26 03:30 | Claude (Claude Code) | Phase 2's choices (5 to 10). |
| 0.1 | 12-10-26 03:19 | Claude (Claude Code) | Created, with phase 1's choices and D2. |
