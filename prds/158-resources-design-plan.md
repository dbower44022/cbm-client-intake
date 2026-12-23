# 158 — Technical design of the Resources feature

Last Updated: 12-22-26 23:39 · Revision 0.8 (draft, in design) — change log at the end.

## Where we stopped

- **Decided:** RD1, object storage at the current hosting provider; RD2, files and videos travel straight from it by a link that expires; RD3, the backup copy is at a different provider; RD4, uploads are checked by strict rules built into the application; RD5, access records are kept for good; RD6, 25 dollars a month per chapter and 10 questions a month per client; RD7, the central administrator sets each chapter's dollar limit.
- **Question asked:** whether a client sees only Clients and Public resources, inferred under RS9 (question 8).
- **Open:** what the event record's "resources" link holds.
- **Next step:** write the chosen design and the tasks for the coordinator.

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
- The central application's web and worker components each run on the smallest size, `basic-xxs`, one instance. Verified 12-22-26, read from the hosting account.
- No upload in the application is scanned for harmful content today. Inferred from a search of the repository for scanner names, 12-22-26.
- ClamAV, the free scanner a system can run itself, asks for at least 3 GiB of memory. From a web search quoting its documentation, 12-22-26; the page itself was not opened.
- Backblaze B2, an object storage provider, lists 6.95 dollars per TB a month with the first 10 GB free. From a web search of its pricing page, 12-22-26; to be read again when the account is opened.
- Prices of the AI models, per million tokens read and written: Claude Opus 5.6 4 and 20 dollars, Claude Sonnet 5.6 2 and 10, Claude Haiku 5.5 0.10 and 0.50 (prompts up to 100,000 tokens). Verified in Anthropic's pricing page, 12-22-26.
- The application's comparable assistants (training help, integrations, Analytics) each default to a limit of 25 dollars a month. Verified in `core/config.py`, 12-22-26.
- One assistant question costs about 8 cents on Claude Sonnet 5.6 with 100 resources. Estimated, not measured: about 300 tokens for each resource's title, description and summary, and 1,000 to 2,000 tokens written. The cost grows with the number of resources.

## Rulings

- **RD1 — Resource files and private videos are kept in object storage at DigitalOcean, the current hosting provider** (option A, Doug, 12-22-26: "a"). Titles, versions and access records stay in the central database. Costs, named when decided: the provider makes no backups, so a nightly copy and a proved restore are part of the build; a video plays as the file uploaded, with no automatic lower quality for a slow connection. Not chosen: a paid private video service (B), the central database (C), a Google shared drive (D). Condition: a small trial first proves that a file opens only through a link that expires.

- **RD2 — A file or a private video travels straight from the object storage to the browser, by a link that expires** (option A, Doug, 12-22-26: "straight from the object storage, by a link that expires"). The chapter's application checks the person and the access is recorded before the link is given: a few minutes for a file, a few hours for a video. Costs, named when decided: until it expires, a copied address works for anyone; a video link already given keeps working after a mentor switches off the client's link (RS19), while nothing new opens. Not chosen: through the chapter's application (B), files by A and videos by B (C).
- **RD3 — The backup copy of the files is kept at a different provider** (option B, Doug, 12-22-26: "b"). It is made every night, and a restore is proved before members use Resources. Cost, named when decided: a second account, bill and set of keys, which someone must own and keep paid. Not chosen: the same provider in a different region (A).
- **RD4 — An uploaded file is checked by strict rules built into the application** (option A, Doug, 12-22-26: "strict rules built into the application"). Only current Word, PowerPoint, Excel, PDF, picture and video files are accepted; the content must match the file type; a file that carries macros or embedded files is refused. A person still approves every file before it is published. Costs, named when decided: no search for known viruses, so a harmful PDF could pass; a useful spreadsheet that relies on macros is refused. Not chosen: an outside scanning service (B), a scanner we run (C). Either can be added later.
- **RD5 — The record of who opened what is kept for good** (option A, Doug, 12-22-26: "a"). The build includes a way for an administrator to remove one person's history on request. Cost, named when decided: the central system gathers a growing history of what identifiable people read. Not chosen: removing the person after three years and keeping the count (B).
- **RD6 — The assistant's starting limits are 25 dollars a month per chapter and 10 questions a month per client** (option A, Doug, 12-22-26: "a"). Both are settings. Cost, named when decided: a keen client may reach 10 in one sitting and is then pointed to their mentor until the next month. Not chosen: 50 dollars and 20 questions (B).
- **RD7 — The central administrator sets each chapter's monthly dollar limit; each chapter sets its own number of questions per client** (option A, Doug, 12-22-26: "a"). The chapter is warned at 80 percent of its limit. Cost, named when decided: a chapter that runs out must ask the central administrator and wait. It changes the Records draft of the requirements: three chapter settings, not four. Not chosen: the chapter sets both (B).

## Decided without a stop (announced)

- **The pages are served by the chapter's own application**, as RS7 and RS8 imply; only the central Committee's review is on the central system. The chapter's server asks the central system with the chapter token it already holds (`central/CLAUDE.md`), after its own check of the member's sign-in or the client's link.
- **A new version reaches every chapter at once**, because a chapter asks the central system each time and keeps no copy. The fault topic 145 met, a chapter serving an old copy, cannot occur here.
- **While the central system is down**, the Resources pages say in plain words that resources are unavailable for the moment. RS20 accepted this cost.
- **The backup provider is Backblaze B2**, unless Doug names another: files are copied to it with the same kind of access as the main storage. Doug opens the account when the build reaches that task.
- **The workbook behind an ordinary chart is allowed.** A chart in a presentation normally holds its figures as an embedded workbook, so refusing every embedded file (RD4) would refuse ordinary presentations. Such a workbook is checked by the same rules; every other embedded file is refused.
- **Access records are kept on the central system, without a client's name.** A client is known there by the chapter and the client's record number; the chapter's own application adds the name when it shows the list on the client's record.
- **A public visitor's view or download is counted, not named**, because nobody knows who the visitor is. RS21 names members and clients only.
- **Ordinary search is the central database's own text search**, over title, description, content summary and category. It needs no new service.
- **The assistant reads the title, description and summary of every resource the person may see**, not a shortlist picked by keywords, because RS10 asks it to "go through all the content". It is never given a resource the person may not open.
- **The assistant starts on Claude Sonnet 5.6**, as a setting. Before go-live, the same sample questions are put to Claude Opus 5.6 and Claude Haiku 5.5, and the answers and costs compared.
- **A video's summary is made from its transcript**, uploaded with the video. Without one it is made from the description alone, and the review screen says so.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-22-26 13:09 | Claude (Claude Code, design session) | Started: the problem, the first facts, the first question. |
| 0.2 | 12-22-26 14:37 | Claude (Claude Code, design session) | Ruling RD1: object storage. |
| 0.3 | 12-22-26 14:38 | Claude (Claude Code, design session) | Ruling RD2: a link that expires. Two announced decisions: new versions, and a central outage. |
| 0.4 | 12-22-26 14:42 | Claude (Claude Code, design session) | Ruling RD3: the backup at a different provider. Facts for the upload check. |
| 0.5 | 12-22-26 14:44 | Claude (Claude Code, design session) | Ruling RD4: strict upload rules. Announced: charts, client names kept out of the central system, public visits counted. |
| 0.6 | 12-22-26 14:52 | Claude (Claude Code, design session) | Ruling RD5: access records kept for good. Announced: search, what the assistant reads, its model, video summaries. |
| 0.7 | 12-22-26 22:52 | Claude (Claude Code, design session) | Ruling RD6: the assistant's starting limits. |
| 0.8 | 12-22-26 23:39 | Claude (Claude Code, design session) | Ruling RD7: who sets the assistant's limits. |
