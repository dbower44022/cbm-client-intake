# 166 — The look of the home page's Reminders

Last Updated: 12-23-26 01:32 · Revision 0.1 — change log at the end.

Doug approved the drawing in the session "Date picker month selection in engagement" on 12-23-26 about 01:32, and told it: "yes, send it to the coordinator to build and release" (as that session reports). The drawing is `drawing-0.4.html` in this folder (made-up names); its working page is https://claude.ai/artifact/YLKSgFduxyjCdvXXGgKoGB.

**Why:** the word "Dismiss" repeated down the panel blends with the other text and does not look like a button.

**What he approved**

1. One column, always. It replaces his ruling of 12-02-26 that staff and course rows sit two to a line.
2. One line per reminder: the coloured word, the name, the reason beside the name; it wraps when there is no room. Rows about 42 pixels high, contents centred.
3. Dismiss becomes a small x in a bordered square at the right end of the row: 20 pixels square, an 8 pixel x, soft red #c8605a, border #ecc9c7, white fill, darker red under the pointer or with focus; the area that responds is about 40 pixels. Tooltip "Dismiss"; the spoken name stays "Dismiss: <name>". What a dismissal does is unchanged.
4. The whole row shades when the pointer or the focus is in it.
5. "Show N more …" becomes a full-width button row: background #e8eef6, darker under the pointer, a down arrow at the right in line with the x's, turning up while open. Pressing anywhere on it works.
6. Chapter News: the same x and one-line row for an item that can be dismissed. "I have read this" stays as it is.
7. Shorter words: "Session of Oct 23: still marked Scheduled" and "Session of Dec 18: no notes yet", without the session's title. Cost told to Doug: two sessions with one client are told apart only by date.

*Join* and *Open in My Events* stay as they are.

**Settled by the coordinator:** a session of an earlier year shows its year ("Session of Oct 23, 2025"). The training bar's Dismiss and the News rows outside the home page are left alone.

**Exceptions to write into `UI-STANDARDS.md`:** UI-20 (quiet row buttons, one button size), UI-6 (red means overdue or at risk), and UI-19, which names the Dismiss button.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-23-26 01:32 | Claude (Claude Code, coordinator) | First version, from that session's message and drawing. |
