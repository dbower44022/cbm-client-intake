# 158 — Technical design of the Resources feature

Last Updated: 12-22-26 14:37 · Revision 0.2 (draft, in design) — change log at the end.

## Where we stopped

- **Decided:** RD1, object storage at the current hosting provider.
- **Question asked:** how a file or a private video travels to the person's browser, and what a copied address gives a stranger (question 2).
- **Open:** versions and a central outage; search and the assistant; the access record; checks on an uploaded file; the backup of the object storage.
- **Next question:** what a chapter shows while the central system is down.

## The problem, in Doug's words

"technical design of the Resources feature: how resource files, videos and their records are stored on the central system, versioned, searched, protected and served to members, clients and the public, and how every view and download is recorded. The requirements are settled (rulings RS1 to RS23); this topic designs the storage, serving and search." (12-22-26)

The requirements are the document "Resources — Level 1 requirements", revision 0.3: https://claude.ai/artifact/18Th6GoyYNknzFfyjx8RvU. Read in full for this plan on 12-22-26.

## Facts

- The central database (`bma-central-db`) is one node with 1 GB of memory and 10 GB of storage. Verified 12-22-26, read from the hosting account.
- A database of that size allows the application 22 connections. Verified for production's database from the provider's table (`OPEN-ITEMS.md` #79); inferred for the central one, which has the same size.
- No object storage is used by the application today. Inferred from a search of the repository's documents and Python code, 12-22-26; the hosting account's storage list was not read.
- DigitalOcean Spaces, the provider's object storage, costs 5 dollars a month with 250 GiB stored and 1,024 GiB downloaded, then 0.02 dollars per GiB stored and 0.01 per GiB downloaded. Verified in its pricing page, 12-22-26.
- Spaces keeps versions of a file when versioning is switched on, offers access keys limited to one storage bucket, and has **no built-in backups**. Verified in its limits page, 12-22-26.
- Links to a Spaces file that expire after a set time (presigned URLs) are mentioned in its limits page, not described as a feature on the pages read. To be proved by a trial before task 1 relies on them.
- A training picture is stored in the central database, 2 MB at most (`prds/145-course-editor-plan.md`, D8). Verified.

## Rulings

- **RD1 — Resource files and private videos are kept in object storage at DigitalOcean, the current hosting provider** (option A, Doug, 12-22-26: "a"). Titles, versions and access records stay in the central database. Costs, named when decided: the provider makes no backups, so a nightly copy and a proved restore are part of the build; a video plays as the file uploaded, with no automatic lower quality for a slow connection. Not chosen: a paid private video service (B), the central database (C), a Google shared drive (D). Condition: a small trial first proves that a file opens only through a link that expires.

## Decided without a stop (announced)

- **The pages are served by the chapter's own application**, as RS7 and RS8 imply; only the central Committee's review is on the central system. The chapter's server asks the central system with the chapter token it already holds (`central/CLAUDE.md`), after its own check of the member's sign-in or the client's link.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-22-26 13:09 | Claude (Claude Code, design session) | Started: the problem, the first facts, the first question. |
| 0.2 | 12-22-26 14:37 | Claude (Claude Code, design session) | Ruling RD1: object storage. |
