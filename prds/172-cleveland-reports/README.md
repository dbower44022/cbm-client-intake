# 172 — Four reports from Cleveland

Last Updated: 12-24-26 11:05 · Revision 0.2 — change log at the end.

Read on the production central system on 12-24-26. Members' names are left out on purpose.

1. **1E89EB6C, Chapter News still says unread.** By plan § 6.3, read means dismissed or acknowledged; opening does not count. Repaired: an unread item under Past news has its ×. **For Doug (172.1):** should opening a Normal or Pinned item clear it from the count? A, keep the rule; B (recommended), opening clears it and the item stays until dismissed, which needs a new receipt value in every chapter's CRM and makes read reports count opening; C, keep the rule and change the word, such as "1 to clear".
2. **C5A54BCE, Home closed the tab.** It could, when the home page's tab had been closed or had moved on. Repaired: Home always ends on the home page.
3. **DF4D2A91, the form does not change for an event or a success story.** Both ask about a person; with nobody named and no follow-up, the report never reaches the review list. **For Doug (172.2):** A, wording and order only, no CRM field; B (recommended), a form for each with five CRM fields (`eventName`, `eventHost`, `peopleReached`, `storyText`, `storyConsent`), every story on the review list until seen; C, B plus choosing the event from the chapter's calendar.
   - Event: its name (required), who held it, its ZIP code, about how many people, and "Did you meet someone we should record?", which opens today's person block.
   - Success story: whose it is, what happened (required), and "Have they agreed that we may share it?": Yes, No or Not asked.
4. **6B99CAD4, too many days without contact.** The date now moves for an email from the chapter mailbox with the client in To or Cc. It does not for Bcc, a group address, a personal mailbox, or a message holding "unsubscribe" or "view in browser", such as a forwarded announcement. **For Doug (172.3):** should a member's own email count with the client in Bcc, or with "unsubscribe" in it? Recommended: yes, for the date only; the cost is that a mass mailing by Bcc counts as contact with every client on it. **The look, 12-24-26 11:05, read only:** this client's date was among the 94 corrected on 12-23-26. On the day of the report it stood at Oct 8, 75 days before; it now stands at Nov 23, which was 29 days, as the member expected. So the report is cured, and **172.3 is settled by the coordinator: nothing is changed** until a real case needs it.

**Answers to the reporters** go out only with Doug's yes, after the release:

- 1E89EB6C: "Thank you, this was confusing. For now, press the small × at the right of the item; it is now also there under Past news, and the number goes down at once. Soon, opening an item will be enough."
- C5A54BCE: "Home could close the tab without showing the home page if the home page's own tab had been closed or had moved on. Home now always takes you to the home page."
- DF4D2A91: "You are right: these two choices still ask about a person. We are designing a form for each. Until then, leave the person boxes empty and describe the event or story under 'Anything we should know?'. For a success story, answer Yes to follow-up so the team sees it."
- 6B99CAD4: "You were right: the date was too old. It is corrected, and the count now moves when you email a client from your chapter address with the client in To or Cc. An email sent by Bcc or to a group address, or a forwarded newsletter, is not counted."

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-24-26 11:05 | Claude (Claude Code, coordinator) | Doug chose B for the news and for the ambassador form; the look at 6B99CAD4; two answers reworded. |
| 0.1 | 12-24-26 10:29 | Claude (Claude Code, coordinator) | First version, from the helper's report. |
