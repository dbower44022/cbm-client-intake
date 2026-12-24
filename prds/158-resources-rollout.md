# 158 — Resources: the rollout

Last Updated: 12-23-26 19:22 · Revision 0.3 — change log at the end.

**Status:** draft. Nothing here has been run. No bucket, key or subscription exists because of this file. Every step that changes a live system waits for Doug's go, given in words for that step.

This is the plan file named by tasks 2, 5, 8 and 10 of `prds/158-resources-design-plan.md`. It holds task 2's live steps: object storage switched on in the Association's hosting account, the test bucket and its key, and the trial ruling RD1 requires. Tasks 5, 8 and 10 add their steps here when they are built.

## What it costs

- **5.00 dollars a month**, for the whole account, whatever the number of buckets. It includes 250 GiB stored and 1,024 GiB downloaded. More costs 0.02 dollars per GiB stored a month and 0.01 dollars per GiB downloaded. Uploads cost nothing. Read on 12-23-26 in the provider's pricing page: https://docs.digitalocean.com/products/spaces/details/pricing/
- **Making the first bucket starts the subscription**, and deleting every bucket ends it, charged by the hour. There is no separate switch. Same page.

## Before the steps

- The release that carries task 2 is live on the Association's test application (`bma-intake`, app id `1944c6a4-ac65-4982-bad1-d3f637d91fb5`, https://apps.businessmentorsassociation.org/). `/healthz` there reports its version. All of its new switches are off, so nothing on any page changes except new rows in System Settings.
- The runbook page for Doug is written from these steps, with every value copied from its source and checked (`coordination/helper.md`, rule 10). This file names the steps. It is not that page.
- Doug makes the key and enters it himself. It is shown once, and it never passes through a chat, a file or a command line.

## Step 1 — make the test bucket (starts the 5 dollars a month)

In the Association's hosting account, DigitalOcean, *Spaces Object Storage*, *Create a Spaces Bucket*:

- Datacenter region: `nyc3`. The application runs in New York (read from the hosting account, 12-22-26). The region cannot be changed later.
- Storage type: **Standard Storage**. Cold Storage has no CORS rules.
- Content Delivery Network: **off**. A signed link gains nothing from it and may be charged twice (https://docs.digitalocean.com/products/spaces/details/limits/).
- Name: `bma-resources-test`. Names are shared by all the provider's customers; if this one is taken, any name with `test` in it. The trial refuses a name without it.

**Dry run:** the page's Summary shows the price and the choices before *Create a Spaces Bucket* is pressed.
**Undo:** delete the bucket. If it is the account's only bucket, the charge ends. The provider removes a deleted bucket after two weeks or more, without a charge meanwhile, and its name cannot be used again until then (its page, read 12-23-26).
**Doug's go must name:** the bucket, the Association's account, and 5 dollars a month.

## Step 2 — the bucket's settings

In the bucket's *Settings* tab:

1. *File Listing* reads **Restrict File Listing**, the provider's default. Files are private by default too.
2. *CORS Configurations*, *Add*. Origin `https://apps.businessmentorsassociation.org`; Allowed Methods `PUT` only; Allowed Headers `content-type` and `x-amz-acl`; Access Control Max Age `5`.

**Dry run:** none is offered; the form is read back before *Save CORS Configuration*.
**Undo:** delete the rule.
**Doug's go must name:** the bucket and that one address.

The rule lets a browser on that address upload with a link the central system signed. It gives nobody access by itself.

## Step 3 — make the key and enter it

1. *Spaces Object Storage*, *Access Keys*, *Create Access Key*. Scope **Limited access**, the bucket `bma-resources-test` only, permission **Read/Write/Delete**, name `bma-intake-resources-test`.
2. In the Association's application, System Settings (`/setup`), under *Resources file storage*: region `nyc3`, bucket `bma-resources-test`, then the access key and the secret key. The two parts of the key are stored encrypted and never shown again.

**Dry run:** the trial's dry run (step 4) says which of the four values are set, without showing any key.
**Undo:** delete the key in *Access Keys*: every link signed with it stops working. Then reset the four settings.
**Doug's go must name:** the key, limited to that one bucket, entered in the Association's System Settings.

## Step 4 — the trial

DigitalOcean, the Association's account, Apps, `bma-intake`, Console, component `web`.

1. **Dry run.** It contacts nothing.
   - `cd /app`
   - `.venv/bin/python scripts/resources_storage_trial.py --bucket bma-resources-test`
   - Expected: *Dry run: nothing was contacted*, the region, *Access key: set*, *Secret key: set*, the chapter's address, and the 17 checks.
2. **The trial.**
   - `.venv/bin/python scripts/resources_storage_trial.py --bucket bma-resources-test --apply`
   - It writes about a dozen small files, checks, deletes them, and ends within two minutes.
   - Expected: 17 lines that start with *pass*, *The trial's own files are deleted.*, then *The trial passed: all 17 checks.*

**Undo:** none is needed. If a file cannot be deleted, the script names it.
**Doug's go must name:** running the trial against `bma-resources-test`.

**If a link does not expire, the script says STOP: rulings RD1 and RD2 go back to Doug**, and tasks 3 onward wait. A failure of *private*, *plain* or *altered* is treated the same way, because each means that a file opens without a valid link. Any other failure goes to the coordinator first.

**What the trial does not prove.** The two browser checks send the requests a browser sends, but no browser is used; task 6 or 7 proves it on a page. A video is tested with 1 MB of random bytes, not a real film, and a 2 GB upload or move is not tried.

## The words to ask Doug for

> **158.2** — May I switch on file storage for the Association's test system? It costs 5 dollars a month, from the day the first bucket is made until the last is deleted. You would make one private test bucket, `bma-resources-test`, in the Association's DigitalOcean account, allow uploads to it from https://apps.businessmentorsassociation.org only, make one key limited to that bucket, and enter it in System Settings. Then the trial runs: it puts about a dozen small files in the bucket, proves that a file opens only through a link that expires, and deletes them. No page changes for anyone.
>
> The go, in your words: **"Go: make the test bucket bma-resources-test in the Association's account at 5 dollars a month, with its upload rule and its key, and run the storage trial on it."**

## The trial's result, 12-23-26 19:18

Run on `bma-resources-test` in nyc3, from the Association's web console, on Doug's go (158.2). **16 of the 17 checks passed**, every check of rulings RD1 and RD2 among them: nothing opens without a link, a changed link is refused, and both links are refused after they expire. A browser may upload from the Association's address and from no other. The trial's files are deleted.

**The one failure: "A file replaced after its check is not moved".** The store ignores the condition `x-amz-copy-source-if-match` and copies a file that was replaced since it was read. The trial asks this of the store itself, past the application's own looks. `Storage.move` still catches it: after the copy it compares the new file with the checked one, and deletes it when they differ. But the store cannot be relied on for this, so:

- **Task 4 checks the file only after it has been moved** out of *incoming*, to a holding place no upload link can reach, and gives it its permanent name after the check. Then a file cannot be replaced between the check and the use. The comparison uses the store's MD5 mark, which a person who makes both files can match on purpose, so the move alone is not proof.
- The trial's check changes to match: `Storage.move`, with the file replaced between its look and the copy, must refuse and leave nothing behind.

**Run again 12-23-26 22:36, on 0.520.0, with that check changed: all 17 passed.** Still owed: one large video.

## Still to settle before a real file is stored

- **The bucket's versioning.** The design switches it on. The provider offers it only through its interface for programs, with a key that has full access to every bucket (https://docs.digitalocean.com/reference/api/spaces/). A picture in its guide shows an *Object Versioning* section on the bucket's *Settings* tab, so look there in step 2, and change nothing. With it on, a deleted or refused upload stays in the bucket, unseen and charged for, until a rule removes old copies. The trial does not need it. The production steps (task 11) must hold both: versioning, and the rule that removes old copies after a set number of days.
- **The Association's nightly reset.** It empties the application's record tables, and the bucket is not part of it, so files would stay with no record. Task 3 must say whether the Resources tables are emptied.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-23-26 19:22 | Claude (Claude Code, coordinator) | The trial's result, and what it changes in task 4. |
| 0.2 | 12-23-26 10:54 | Claude (Claude Code, coordinator) | How long a deleted bucket is held, corrected. Doug's steps are on a runbook page, `prds/158-storage-runbook.html`. |
| 0.1 | 12-23-26 00:05 | Claude (Claude Code, helper 158-storage) | First version: task 2's live steps, the confirmed price, and the words of the go. |
