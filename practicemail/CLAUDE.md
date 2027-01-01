# CLAUDE.md — the practice mailbox (`practicemail/`)

Last Updated: 01-01-27 17:05 · Revision 0.2 — change log at the end.

Loaded when a session works in this folder. A training system's page, `/practicemail/`, where trainees read and answer the practice emails of the courses (#156, ruling 156.7). Plan: `prds/156-practice-mailbox-plan.md`.

- **It exists only on a training system:** `PRACTICE_MAIL`, `PRACTICE_MAILBOX` and `SANDBOX_ADDRESS_DOMAIN` must all be set (`rules.active`). Otherwise the page and every endpoint answer 404 and no menu names it.
- **Every limit is in `rules.py`, on the server.** The page never decides who may be written to. `service.open_mailbox` is the one place a Gmail client is made, always for the address in the setting.
- **The training mail domain is `PRACTICE_MAIL_DOMAIN`, or the mailbox's own domain while that is empty.** It must lie beneath the chapter's own mail domain or the mailbox's, because mail may be sent to any address on it.
- **A mailbox at another domain than the training one is borrowed** (`rules.borrowed`): it holds somebody's own mail too. There a conversation shows only when **every** message in it is practice mail, of any age and in any folder (`rules.is_private`, `service._all_practice`). A new endpoint that reads a message must ask both. Google's rule must add the header `X-Gm-Original-To`; a message without it came to the owner directly and is private.
- **A member's mailbox is refused, with one exception:** the testers' standing test member, `rules.TEST_MEMBER`, on a training system, with a training mail domain of its own. It is a constant on purpose. Never make it a setting, a CRM field or a list: a wrong value there would show a real member's mail to every trainee.
- **Who wrote a practice message is in its Reply-To,** because Google sends it under the mailbox's own address. `ops/` reads every message through `rules.as_person`; a new reader of the shared mailbox in `ops/` must too.
- **One Gmail thread holds many people's mail** (one mailbox receives every copy), so a row is a thread and a person, and a conversation is filtered by person.
- **Mail to the mailbox's own address is never shown:** it is Google's, such as security notices.
- **Nothing is moved to the bin:** that needs `gmail.modify`, which is not granted. Mail older than `DAYS_SHOWN` is not shown.
- **Addresses here are text, not compose links** (an exception to UI-14): the shared composer would send as the member, not as the practice person.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 01-01-27 17:05 | Claude (Claude Code, helper 156-marketing-courses) | `PRACTICE_MAIL_DOMAIN`, a borrowed mailbox, and the one member's mailbox allowed (Doug, 01-01-27: no mailbox of its own). |
| 0.1 | 01-01-27 12:58 | Claude (Claude Code, helper 156-practice-mailbox) | First version. |
