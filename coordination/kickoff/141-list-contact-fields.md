# Kickoff prompt — adding contact fields to a marketing list (design session)

Last Updated: 12-16-26 02:08 · Revision 0.1 — change log at the end.

Doug starts this design session by opening a new Claude Code session in `~/Dropbox/Projects/cbm-client-intake` and typing: `Role: design session. Topic: 141-list-contact-fields. Read coordination/design-session.md, then coordination/kickoff/141-list-contact-fields.md, and begin.` The session reads everything below the line.

---

Role: design session. Topic: 141-list-contact-fields. Read coordination/design-session.md.

Operating mode: DETAIL.

## What this session is for

Doug wants contact fields added to a marketing list. A marketing list is a list of people in Marketing Management, the application at `/campaigns`, that a campaign is sent to. This session gathers what he wants, analyses it and produces a plan. **It writes no application code and changes no live system.** Its one deliverable is a plan document, `prds/141-list-contact-fields-plan.md`, with Doug's rulings recorded word for word and, as its last section, "Tasks for the coordinator".

Work the way Doug works: one question per reply, each option with its benefit and its weakness, one recommendation with its cost, then stop. Use full terms, define any named thing before asking about it, and read the time from `date` for every reply. Never use a popup question widget. Whenever Doug is asked to read a document or a part of one, give its absolute path with the line, as a link he can open (his rule of 12-15-26).

The session that wrote this prompt is the coordinator. It assigns every version number and every `OPEN-ITEMS.md` number and merges to `main`. This session does not push, does not edit the root `CLAUDE.md`, `CHANGELOG.md`, `pyproject.toml`, `uv.lock`, `OPEN-ITEMS.md` or anything under `coordination/`, and works in the worktree `~/work/141-list-contact-fields-design` on the branch `design/141-list-contact-fields`, created from `origin/main` (never inside Dropbox).

## The problem, in Doug's words

Doug, 12-16-26 02:08: "Adding contact fields to a marketing list." **That sentence is all he has said.** The coordinator did not ask further, because design discussion belongs here. The first job of this session is to gather what he means, before proposing anything. The sentence can be read at least four ways, and the session must not pick one for him:

- more columns of a person's details shown on a list's members page;
- more of a person's details carried when a list is sent to the mailing service the chapter uses, so a message can address the person by them;
- more of a person's details offered as conditions when a list is built (who belongs on it);
- more of a person's details kept on the list's own record of a member.

Ask what he was doing, on which screen, what he could not do, and what he expects instead.

## Facts established — verify any you build on

From the root `CLAUDE.md`, `campaigns/CLAUDE.md` as cited by this week's helpers, and the helpers' reports of 12-14-26 to 12-16-26, at `origin/main` v0.494.0. The coordinator did not re-read the lists code for this prompt; read `campaigns/CLAUDE.md`, `campaigns/lists_router.py`, `campaigns/audience.py`, `campaigns/frontend/listview.js`, `campaigns/frontend/list-members.js` and the mailing service's sync code before relying on any.

- **Marketing Management is one arc with binding, append-only rulings:** `prds/prospect-marketing/README.md` first, then `rulings.md` (rulings 1 to 139 and later) and `build-plan.md`. **One session on that arc at a time.** Read the rulings on lists, list members, audiences and the mailing service before asking Doug anything they already settle; a new ruling of this session is added to the plan and, by the build, appended to `rulings.md`.
- **The screens that exist:** the list of lists (filters Type, In Constant Contact, Status); a list's members page (the server filters and counts it; filters Reachable by and Brought in by; it scrolls and never pages); Edit list with its members and its own tick column; three older Lists screens, shown only where the newer ones are switched off.
- **A list's member can be a lead or a contact.** A record from an outside source is a lead; where it came from is its Lead Source. A link names a person by lead code, never by a CRM id.
- **A column may not be hidden** (UI-37, Doug 12-12-26: no column is ever hidden on any kind of screen; a grid that does not fit scrolls sideways with its first column pinned). An earlier "Columns ▾" choice on the members page was withdrawn by that rule. Adding columns therefore widens the grid for everyone.
- **A grid's filters are declared to the shared toolbar** (UI-31), and since v0.485.0 a panel is drawn in one of two forms by counting the choices; since v0.488.0 Reachable by and Brought in by can take several values behind the setting `FILTER_SEVERAL`.
- **A person's contact details are changing shape.** Topic 136 (`prds/136-contact-details-plan.md`, released behind the setting `CONTACT_DETAILS`, on at the Association's system only) gives a contact several emails, phones, postal addresses and companies, each with a label and dates, and one definition of which are current (`core.contact_details.is_current`). Any contact field this topic adds must say which value it means: the primary current one, every current one, or the CRM's own built-in field.
- **Consent and opt-out are on the Contact:** the text-message opt-in (`cSmsOptIn`), the email opt-out and invalid marks on an address, and the mailing list's unsubscribe pull. A field shown or sent with a list must not weaken them.
- **The chapter's CRM is the system of record;** a field that does not exist in a chapter's CRM is feature-detected from metadata, and a change to a chapter's CRM is by script, dry run first, with Doug's go.
- **A staff-only field is never shown in the Workspace Directories** (`directory.service.STAFF_ONLY_FIELDS`); whether a marketing list may show such a field is a question for Doug.

## What to analyse, once Doug has said what he wants

- Which fields, from which record type (the Contact, the lead, the company), and which value where a person holds several.
- Where the fields are read: the application's own database, or the CRM at each page load, and what that costs on a list of thousands (a CRM list read returns at most 200 rows a request).
- What the members page, the export, and anything sent to the mailing service each do with the new fields, and whether they must agree.
- Who may see the fields (the Marketing Admin Team gates the application) and whether any is sensitive.

## The deliverable

`prds/141-list-contact-fields-plan.md`: the problem in Doug's words, the facts with how each was verified, the options considered, his rulings word for word, the chosen design, what is deliberately left out, and "Tasks for the coordinator" (each task: name, what it delivers, files touched, what it depends on, its switch if any, changes to a chapter's system, checks, and where it stops for Doug).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-16-26 02:08 | Claude (Claude Code) | First version, written by the coordinator when Doug opened the topic. |
