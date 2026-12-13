# UI standards build — phase 6 findings, application by application

Last Updated: 12-10-26 17:49 · Revision 0.2 — change log at the end.

What each application must change to meet `UI-STANDARDS.md` when phase 6 of `prds/ui-standards-build-plan.md` reaches it. Collected from Doug's review on the Business Mentors Association with every switch on, and from Claude's own reading. An application's list is worked as part of its conversion, not before.

## Rulings that hold across phase 6

- **My Mentor Profile's two colour-coded checkboxes stay as they are** (Doug, 12-10-26): *Show my profile on the website* (amber box) and *Accepting new clients* (green box). They are the most important controls on that screen, and their colour is deliberate. An exception to UI-6's "colour means status".

## My Mentor Profile (`/mentorprofile/`)

Found by Doug, 12-10-26.

1. **Section headings** (Public profile, Contact information, Personal details) become panels with the navy head band (UI-6), not capitalised serif titles.
2. **Birthday** uses the shared date control (UI-11), not the browser's date box.
3. **The profile photo** gets a proper button, such as *Upload a photo* (UI-20), not the browser's *Choose File* control.
4. **Last name's red asterisk** becomes the word *Required* after the label (UI-28).
5. **Areas of expertise (40 choices) and Industries served (31)** become a searchable list showing the chosen items as chips, instead of walls of checkboxes.
6. **"Mentoring since 11/12/2026"** sits with the profile's other facts and uses the shared date format, *Nov 12, 2026* (UI-32).
7. **The form follows UI-28:** a check as each field is left, *Required* in words, drafts kept, and only changed fields saved; *Save changes* follows UI-20's button rules.

Done already, for every page: the "Signed in as" line beside *Save changes* is folded away by the shared header (v0.433.2).

## Ambassador Activity (`/ambassador/`)

Found by Doug, 12-10-26.

1. **"When did you do it?"** uses the shared date control (UI-11), not the browser's date box.
2. **The activity choices and Yes / No** are outlined white boxes with no clear chosen state; they become filled choices that show which one is picked (UI-20, UI-15).
3. **The form gets a panel title on the navy band**, and **"My activity"** becomes a panel title rather than a large heading (UI-6).

## Shared pieces

1. **The footer runs the text into the version**: "All rights reserved.v0.433.1" has no space. Every page; `frontend/shared/footer.js`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-10-26 17:18 | Claude (Claude Code) | Created with My Mentor Profile's findings and Doug's ruling on its two checkboxes. |
| 0.2 | 12-10-26 17:49 | Claude (Claude Code) | Ambassador Activity's findings and the footer spacing fault. |
