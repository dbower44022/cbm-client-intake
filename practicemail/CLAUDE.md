# CLAUDE.md — the practice mailbox (`practicemail/`)

Last Updated: 01-01-27 12:58 · Revision 0.1 — change log at the end.

Loaded when a session works in this folder. A training system's page, `/practicemail/`, where trainees read and answer the practice emails of the courses (#156, ruling 156.7). Plan: `prds/156-practice-mailbox-plan.md`.

- **It exists only on a training system:** `PRACTICE_MAIL`, `PRACTICE_MAILBOX` and `SANDBOX_ADDRESS_DOMAIN` must all be set (`rules.active`). Otherwise the page and every endpoint answer 404 and no menu names it.
- **Every limit is in `rules.py`, on the server.** The page never decides who may be written to. `service.open_mailbox` is the one place a Gmail client is made, always for the address in the setting.
- **The training mail domain is the mailbox's own domain;** there is no second setting to keep in step.
- **Who wrote a practice message is in its Reply-To,** because Google sends it under the mailbox's own address. `ops/` reads every message through `rules.as_person`; a new reader of the shared mailbox in `ops/` must too.
- **One Gmail thread holds many people's mail** (one mailbox receives every copy), so a row is a thread and a person, and a conversation is filtered by person.
- **Mail to the mailbox's own address is never shown:** it is Google's, such as security notices.
- **Nothing is moved to the bin:** that needs `gmail.modify`, which is not granted. Mail older than `DAYS_SHOWN` is not shown.
- **Addresses here are text, not compose links** (an exception to UI-14): the shared composer would send as the member, not as the practice person.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 01-01-27 12:58 | Claude (Claude Code, helper 156-practice-mailbox) | First version. |
