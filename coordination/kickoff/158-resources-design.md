# Kickoff · 158 — The technical design of the Resources feature

Last Updated: 12-22-26 13:02 · Revision 0.1 — change log at the end.

## The line Doug types into a new session

Role: design session. Topic: 158-resources-design. Read coordination/design-session.md, then /home/doug/Dropbox/Projects/cbm-client-intake/coordination/kickoff/158-resources-design.md, and begin.

## The request, in Doug's words (12-22-26)

"technical design of the Resources feature: how resource files, videos and their records are stored on the central system, versioned, searched, protected and served to members, clients and the public, and how every view and download is recorded. The requirements are settled (rulings RS1 to RS23); this topic designs the storage, serving and search."

## The requirements: read these first

The Claude doc "Resources — Level 1 requirements", revision 0.3 (12-20-26 18:03): https://claude.ai/artifact/18Th6GoyYNknzFfyjx8RvU. Read by the coordinator on 12-22-26. It is not in the repository; the plan's first task copies the rulings in. If the session cannot open it, ask Doug for the text and do not design from the summary below.

What binds this design most, in short (the document's words win):

- **RS1, RS2, RS9:** three audiences: members, clients, the public. A client has a personal link and no sign-in.
- **RS5, RS6:** a pulled resource follows the central version; every version is kept.
- **RS7:** the public page is served by the application. **RS8:** members get a new Resources application.
- **RS10 to RS12:** one central category list; an artificial intelligence (AI) assistant answers from a summary made once, at approval; members and clients use it, the public does not; a monthly limit per chapter and a smaller one per client.
- **RS14, RS19:** a client's link expires after a grace period the chapter sets, and a mentor can switch it off at once.
- **RS20:** everything is kept once, on the central system, and no chapter keeps copies. It replaces an earlier announced decision. Its cost was named: when the central system is down, so are every chapter's resources.
- **RS21:** every view and download is recorded, with who, which version and when; a client's and a member's record show theirs.
- **RS22:** a members-only or clients-only video is never on a public video site and plays only inside the applications.

The document says two parts still wait on Doug's review: the Records draft and the Screens draft. It also leaves open: whether a client sees only Clients and Public resources (inferred), what the event record's "resources" link holds, the first category list, and the first spending limits.

## What is known about today's systems

- The production central system, `bma-central`, has no CRM and tracks the `release` branch, 0.461.0 today (`/healthz`, 12-22-26). Anything built for it arrives with a chapter release.
- Training courses are the nearest pattern (topic 145), and it is the copying pattern RS20 turns away from. On 12-22-26 that pattern showed its cost: a chapter reading from central kept serving an old copy after a course changed (`coordination/QUEUE.md`, 145). The design should say how a new version reaches every chapter at once.
- Training pictures live in the application's own database. Documents live in each chapter's Google shared drive, read by a service account (`docs/CLAUDE.md`). Neither has been judged for resource files or private video.
- A signed personal link with no sign-in exists for surveys (`surveys/CLAUDE.md`); links signed by the worker follow the rule in the root `CLAUDE.md` (a key both processes hold).
- An AI feature with a monthly budget exists in the course editor's draft review (topic 145, task 6).
- The applications' database allows few connections (`OPEN-ITEMS.md` #79), so large files must not be read through it without thought.

## What to analyse

1. Where files and private videos are kept, with the cost of each choice in money, work and risk; backups, and how a restore is proved.
2. How a file or a private video reaches an allowed person and nobody else: members, a client by link, the public; what a copied address gives a stranger.
3. Which system a member's or client's browser talks to, the chapter's or the central one, and how a chapter proves who is asking.
4. Versions, and what a chapter shows while the central system is down.
5. Search across titles, descriptions, summaries and categories, and what the assistant reads.
6. The access record: where it is kept, how it reaches a client's and a member's record, what a video "view" means, and how long it is kept.
7. Checks on an uploaded file: type, size, harmful content.

## The deliverable

`prds/158-resources-design-plan.md`, ending in "Tasks for the coordinator", written one question at a time with Doug (`coordination/design-session.md`). No product name in the Level 1 document; product names belong here, in the design.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-22-26 13:02 | Claude (Claude Code, coordinator) | First version, from Doug's message and the requirements document. |
