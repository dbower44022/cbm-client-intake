# 158 — Technical design of the Resources feature

Last Updated: 12-22-26 23:42 · Revision 0.9 (for Doug's review) — change log before *The chosen design*, because the tasks must come last.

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
- **RD8 — A client never sees a resource marked for members only** (option A, Doug, 12-22-26: "never, with no exception"). It confirms what the requirements inferred under RS9. To give one to clients, the committee that owns it changes its audience. Cost, named when decided: a mentor must ask the committee even for one client, and the change opens it to every client. Not chosen: a mentor may share one with one client (B).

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
| 0.9 | 12-22-26 23:42 | Claude (Claude Code, design session) | Ruling RD8. The chosen design, what is left out, and the tasks for the coordinator. For Doug's review. |

## The chosen design

### Where things are kept

- The central system holds everything (RS20). Its database holds the records; object storage holds the files (RD1). A chapter keeps no copy of either.
- **One private storage bucket per central system**: one for the Association's test central system, one for production, each with its own access key limited to that bucket. Nothing in a bucket can be read without a link the central system has signed.
- **A file is never overwritten.** Each version has its own name in the bucket, made from the resource, the version and a random part. The bucket's own versioning is also switched on, as protection against a mistaken deletion.
- A public video on a public video site is a web address on the version, with no file (RS22). A members-only or clients-only video is always a file in the bucket.

### The records (new tables on the central system)

`central_resource`, `central_resource_version`, `central_resource_submission`, `central_resource_listing` (the chapter list entry), `central_resource_rating`, `central_resource_flag`, `central_resource_link` (the client's link), `central_resource_category`, `central_resource_access` (the access record), and `central_resource_ai_use` (one row per assistant question or summary: the chapter, the person, the cost). They carry the fields of the requirements' Records draft. A person is a chapter and an internal user id for a member, or a chapter, an engagement id and a Contact id for a client; never a client's name.

### Who sees what: one rule

One function on the central system, `visible`, decides every list, search, resource page, link and assistant question:

- **A member** sees every published central resource and their own chapter's published ones.
- **A client** sees the same set, less every resource marked Members, with no exception (RD8).
- **The public** sees only what the chapter lists, and only resources marked Public.

The chapter's server says which kind of person is asking, because only it can check the sign-in. The central system trusts an enrolled chapter for that, as it already does for reports.

### How a person opens a file (RD2)

1. The browser asks the chapter's application.
2. The chapter's server checks the sign-in, or passes on the hash of the client's link, and asks the central system with the chapter's token.
3. The central system applies `visible`, writes the access record, and returns a signed link: 5 minutes for a file, 4 hours for a video. Both times are settings.
4. The browser fetches the file straight from the object storage. A file is saved under its title and version; a video plays in the page.

Opening a resource's page is recorded as a view, and asking for the file as a download. For a video, opening its page is the view.

### Uploading and checking (RD4)

1. The browser sends the file straight to an *incoming* area of the bucket, by a signed upload link, so a large file never passes through an application.
2. The central system's worker checks it: the type against the contents; macros, embedded files other than a chart's workbook, and links to outside templates are refused; the unpacked size is limited, so that a small file cannot unpack into an enormous one.
3. A file that passes is moved to its permanent name. A file that fails is deleted, and the person is told which rule it broke.
4. Accepted: current Word, PowerPoint and Excel files, PDF, PNG, JPEG, and MP4 video. Limits: 50 MB for a file, 2 GB for a video. A transcript is a text or caption file.

### Versions and the chapters

A resource points at its current version, and approving a revision moves that pointer. Chapters ask each time, so every chapter follows at once (RS5). The public page alone may reuse its list for up to 60 seconds, to protect the central database; opening a file always asks. Retiring a resource takes it from every list the same way.

### The client's link

- The link is `/resources/c/<token>` at the chapter's own address. The token is random and only its hash is kept. The record names the engagement, the Contact it was sent to, and the mentor.
- On each opening the chapter's server reads the engagement in its own CRM. It refuses the link when the engagement's close date (`closeDate`) plus the grace period has passed (RS14). A closed engagement with no close date counts from its last change, as feedback surveys already do.
- *Switch off link* ends it on the central system at once. A new link never brings back an old one, and never resets the month's question count, because the count belongs to the engagement.

### Search and the assistant

- Search uses the central database's own text search over title, description, summary and category, ordered by fit and then by rating.
- The summary is made once for each version (RS11), when a committee opens it for approval or publication, and the reviewer corrects it before approving.
- The assistant receives the question and the entries `visible` allows, and returns resource numbers with a reason for each. The server drops any number that was not in the list it sent.
- Limits: RD6 and RD7. The cost of each question and each summary is recorded and counted against the chapter. At 80 percent the chapter's administrators are warned; at the limit the assistant says so and ordinary search keeps working.

### Backups (RD3)

- Every night the central worker copies each new file to Backblaze B2 with a key that can add files but not delete them, and compares the two lists. A missing copy raises an alert.
- The records are covered by the central database's daily backups (verified 12-22-26: one each day, the latest that morning).
- **The restore is proved before go-live:** a script restores the files into an empty bucket, checks every file's fingerprint against its record, and opens one of each type.

## What is deliberately left out

- Automatic sending of the client's link (RS13), a separate learning system (RS23), and charging chapters for storage (RS20).
- A video service that adapts to a slow connection (RD1), and a virus scanner (RD4). Either can be added later.
- The event record's link named "resources". What it holds was not found in the repository; nothing here uses it.
- The first category list. The central Committee writes it on the central system before go-live.

## Tasks for the coordinator

Task 1 may run at any time. Tasks 5, 6 and 7 may run side by side once task 4 is released. Every other task waits for the one named under *Depends on*. Every task that changes a page follows `UI-STANDARDS.md`.

1. **Name:** `requirements` (branch `docs/158-resources-design-requirements`)
   - **What it delivers:** the requirements document, rulings RS1 to RS23 included, in the repository, with the two changes this design makes: three chapter settings, not four (RD7), and RS9's inference confirmed (RD8).
   - **Touches:** new `prds/158-resources-requirements.md` only.
   - **Depends on:** nothing.
   - **Switch:** none needed: a document. Undone by a revert.
   - **Changes to a chapter's system:** none.
   - **Checks:** every ruling's text matches the source document, https://claude.ai/artifact/18Th6GoyYNknzFfyjx8RvU, revision 0.3; no product name in it.
   - **Stop for Doug:** no stop.

2. **Name:** `storage` (branch `feat/158-resources-design-storage`)
   - **What it delivers:** the central system can sign an upload link and a reading link, and move, read and delete a file; and the trial RD1 requires.
   - **Touches:** new `central/resources/` package (`__init__.py`, `files.py`), `core/config.py`, the System Settings registry in `setup/` and its test fixture (**every setting of this whole plan is added here**, so no later task touches them), new `scripts/resources_storage_trial.py`, tests. If a signing library is needed, the coordinator adds it to `pyproject.toml` and `uv.lock`.
   - **Depends on:** nothing.
   - **Switch:** `CENTRAL_RESOURCES` for the central role and `RESOURCES` for a chapter, both off by default and read per request. `RESOURCES_PUBLIC_PAGE` and `RESOURCES_CLIENT_LINKS`, off. `RESOURCES_ASSISTANT_DEFAULT_BUDGET`, 0 until go-live.
   - **Changes to a chapter's system:** in the Association's hosting account, object storage is switched on (5 dollars a month) and the test bucket and its key are made. Needs Doug's go. Plan file to write: `prds/158-resources-rollout.md`.
   - **Checks:** the trial, on the test bucket: the file's plain address is refused; the signed link opens it; the same link is refused after it expires; a video can be moved forward and back; a browser upload from a chapter's address works and from another address is refused. **If a link does not expire as described, stop: RD1 and RD2 go back to Doug.**
   - **Stop for Doug:** the trial's result in one paragraph.

3. **Name:** `central-store` (branch `feat/158-resources-design-central-store`)
   - **What it delivers:** the records, the `visible` rule, search, versions, lists, ratings, flags, client links and access records, offered to chapters over the chapter API's next minor version. No screen yet.
   - **Touches:** `central/resources/` (`store.py`, `service.py`, `router.py`), `central/contract.py`, `central/router.py` (mounting only), one new alembic revision, `tests/central_fakes.py`, `central/CLAUDE.md`, tests. **Every chapter endpoint of this plan is declared here**, the assistant's included, which answers "not available yet" until task 10.
   - **Depends on:** 2.
   - **Switch:** `CENTRAL_RESOURCES`; off, every endpoint answers 404.
   - **Changes to a chapter's system:** none.
   - **Checks:** `visible` tested for every audience and every kind of person, through the list, the search, the page and the link; a client never receives a Members resource by any endpoint; another chapter's local resource answers 404 in the same words as an unknown one; an access record is written before each link is returned; a switched-off link is refused on the next request; the contract test passes.
   - **Stop for Doug:** no stop.

4. **Name:** `upload-checks` (branch `feat/158-resources-design-upload-checks`)
   - **What it delivers:** an uploaded file is checked by RD4's rules before anyone else can open it, and its draft summary can be made (RS11). The check runs on a copy no upload link can reach, because the store does not refuse to copy a replaced file (the trial of 12-23-26, `prds/158-resources-rollout.md`).
   - **Touches:** new `central/resources/checks.py` and `summary.py`, `central/resources/service.py` and `router.py`, `worker.py` (one sweep), tests.
   - **Depends on:** 3.
   - **Switch:** `CENTRAL_RESOURCES`. Without the AI key the reviewer writes the summary by hand.
   - **Changes to a chapter's system:** none.
   - **Checks:** a test file of each accepted type passes. Refused, each with its own message: a file with macros, one renamed to another type, one with an embedded program, one linked to an outside template, one that unpacks beyond the limit, one too large. A presentation with an ordinary chart passes. A 2 GB video is checked without being read into memory.
   - **Stop for Doug:** no stop.

5. **Name:** `backup` (branch `feat/158-resources-design-backup`)
   - **What it delivers:** the nightly copy at the second provider, the alert, and the proved restore (RD3).
   - **Touches:** new `central/resources/backup.py`, `worker.py` (one nightly pass), new `scripts/resources_restore.py`, `DEPLOYMENT.md` (a restore section), tests.
   - **Depends on:** 4 (both change `worker.py`).
   - **Switch:** runs only when its key is set; removing the key stops it.
   - **Changes to a chapter's system:** Doug opens the Backblaze B2 account, by a runbook page, and its key is set on the Association's test central system. Needs Doug's go. Plan file: `prds/158-resources-rollout.md`.
   - **Checks:** a new file is in the copy after one pass; a missing copy raises the alert; the restore script rebuilds an empty bucket and every fingerprint matches.
   - **Stop for Doug:** no stop; the restore's result goes in the report.

6. **Name:** `central-review` (branch `feat/158-resources-design-central-review`)
   - **What it delivers:** the central Committee's Resources tab: submissions with the file and its summary, Approve, Return with a note, Decline; publish a revision; retire; flags; categories. For the central administrator: each chapter's monthly limit (RD7) and *Remove a person's history* (RD5).
   - **Touches:** new `central/resources/review.py` and `editor_router.py`, `central/router.py` (mounting only), new `central/frontend/resources.js` and `resources.css`, `central/frontend/index.html` and `app.js` (the tab only), `central/CLAUDE.md`, tests.
   - **Depends on:** 4.
   - **Switch:** `CENTRAL_RESOURCES`; off, no tab.
   - **Changes to a chapter's system:** none.
   - **Checks:** nobody decides a submission from their own chapter; an approved revision is the current version on a chapter's next request; a video without a transcript says so on the review page; removing a person's history keeps the counts; every action is in the central history.
   - **Stop for Doug:** the Resources tab, on a local copy.

7. **Name:** `members-app` (branch `feat/158-resources-design-members-app`)
   - **What it delivers:** the Resources application for every member (RS8): search, category filter, *Our chapter* and *All chapters*, a resource's page with its video or download, ratings, flags, version history, *Suggest a resource*. For the chapter committee (RS15): add, publish, unpublish, submit to central, and the three queues.
   - **Touches:** new `resources/` package (`service.py`, `router.py`, `frontend/`, `CLAUDE.md`), `core/app.py` (mounting), `portal/router.py` (the application's entry), `tests/test_grid_toolbar.py`, tests. The grid follows UI-31.
   - **Depends on:** 4.
   - **Switch:** `RESOURCES`; off, no entry and 404. It also needs the central system to offer the new API version.
   - **Changes to a chapter's system:** none.
   - **Checks:** a member outside the committee team is refused every committee action on the server; with the central system unreachable the page says so in plain words; a new version shows on the next request. Live on the Association's system, as a real non-administrator: find, play and download.
   - **Stop for Doug:** the application, on a local copy, then on the Association's system.

8. **Name:** `client-link` (branch `feat/158-resources-design-client-link`)
   - **What it delivers:** in Client Management, *Send resources link*, *Switch off link*, and the list of what the client opened and when; the client's page; and a member's own list on their Mentor Administration record (RS21).
   - **Touches:** `resources/` (`client.py`, `router.py`, `frontend/client/`), `sessions/config.py`, `sessions/router.py` and the shared sessions frontend (one tab, the mentor domain only), `mentoradmin/` (one list), the email template registry (`named_templates()`), `sessions/CLAUDE.md`, tests.
   - **Depends on:** 7.
   - **Switch:** `RESOURCES_CLIENT_LINKS`.
   - **Changes to a chapter's system:** one email template, made by a script, dry run first, in each chapter's CRM. Needs Doug's go. Plan file: `prds/158-resources-rollout.md`.
   - **Checks:** a Members resource never appears for a client; a link past its grace period and a switched-off link each open a page that says so, with the chapter's contact; the client's name is absent from every request to the central system; the mentor's list shows the right version and time.
   - **Stop for Doug:** the client's page and the Client Management tab, on the Association's system.

9. **Name:** `public-page` (branch `feat/158-resources-design-public-page`)
   - **What it delivers:** the public Resources page with the chapter website's menu, a category filter, keyword search, ratings and downloads (RS7, RS18).
   - **Touches:** `resources/` (`public.py`, `public_frontend/`), `core/app.py` (mounting), `events/pages.py` (its public menu reused, changed only if it must be shared), tests. The page follows the Public pages section of `UI-STANDARDS.md`.
   - **Depends on:** 8.
   - **Switch:** `RESOURCES_PUBLIC_PAGE`.
   - **Changes to a chapter's system:** at go-live, the website's Resources menu entry points to the page. Needs Doug's go for each chapter.
   - **Checks:** only listed Public resources appear; no Members or Clients resource is reachable by a guessed address; a visit is counted without a name.
   - **Stop for Doug:** the page, on the Association's system.

10. **Name:** `assistant` (branch `feat/158-resources-design-assistant`)
    - **What it delivers:** "Describe what you need", in the Resources application and on the client's page, within RD6's and RD7's limits.
    - **Touches:** new `central/resources/assistant.py`, `central/resources/router.py`, `resources/` (`service.py`, `router.py`, `frontend/`, `frontend/client/`), new `scripts/resources_assistant_compare.py`, tests.
    - **Depends on:** 6 and 9.
    - **Switch:** a chapter's limit of 0 turns it off there; the default is 0 until go-live.
    - **Changes to a chapter's system:** the AI key and the first limits on the Association's test central system. Needs Doug's go. Plan file: `prds/158-resources-rollout.md`.
    - **Checks:** with a fake model: a resource the person may not open is never sent and never returned; the 11th client question in a month is refused and points to the mentor; a new link does not reset the count; the 80 percent warning is sent once. Then 20 sample questions on Claude Sonnet 5.6, Claude Opus 5.6 and Claude Haiku 5.5, with answers and measured costs side by side.
    - **Stop for Doug:** the comparison, to choose the model.

11. **Name:** `go-live` (branch `docs/158-resources-design-go-live`)
    - **What it delivers:** the member's and the committee's guide, and Resources switched on in production.
    - **Touches:** new `resources-guide.md`, `DOCUMENTATION-INDEX.md`, `prds/158-resources-rollout.md`.
    - **Depends on:** 1 to 10, and a chapter release that carries them to `release`.
    - **Switch:** those above, switched off again in the reverse order.
    - **Changes to a chapter's system:** on `bma-central`: the production bucket and key, the backup key, a larger server size chosen from a measured load (RS20 asks for a more capable server; it runs on the smallest size today), the first categories, then `CENTRAL_RESOURCES`. Then each chapter's switches, one chapter at a time. Each needs Doug's go.
    - **Checks:** the restore proved on production's own files; one member, one client and one public visitor each open a resource; the client's record shows it.
    - **Stop for Doug:** before each switch.
