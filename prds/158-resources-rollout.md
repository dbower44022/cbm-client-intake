# 158 — Resources: the rollout

Last Updated: 12-24-26 01:51 · Revision 0.8 — change log at the end.

**Status:** steps 1 to 4 were run on 12-23-26 on Doug's go (158.2): the subscription, the test bucket `bma-resources-test`, its key and the trial exist. Nothing else here has been run. Every step that changes a live system waits for Doug's go, given in words for that step.

This is the plan file named by tasks 2, 5, 8 and 10 of `prds/158-resources-design-plan.md`. It holds task 2's live steps: object storage switched on in the Association's hosting account, the test bucket and its key, and the trial ruling RD1 requires. Task 5's live steps are under *Task 5 — the backup copy*. Task 8's are under *Task 8 — the client's link*. Task 9's are under *Task 9 — the public page*, and task 10's under *Task 10 — the assistant*. The whole order, from the test system to the last chapter, is under *Going live*.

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

**Run again 12-23-26 22:36, on 0.520.0, with that check changed: all 17 passed.** **A large file, 12-24-26 10:41:** 1.8 GB of made-up bytes went to the test bucket by an upload link in 29 seconds from the Association's web console, was moved in under a second and kept the same mark, then both places were deleted and read as gone.

## Task 5 — the backup copy

**Status:** draft, 12-23-26. Nothing below has been run. No account, bucket or key at the second provider exists because of this file. Every step waits for Doug's go for that step.

The code is `central/resources/backup.py`, run once a night by the worker, and `scripts/resources_restore.py`. What they do, and the restore's order: `DEPLOYMENT.md` § *Resources: the backup copy and the restore*.

### What it costs

- **Storage: 6.95 dollars per TB a month, the first 10 GB always free.** 100 GB costs about 63 cents a month. Backblaze states no minimum file size and no minimum storage time. Read on 12-23-26: https://www.backblaze.com/cloud-storage/pricing
- **Downloads are free up to three times the average amount stored in the month**, then 0.01 dollars per GB. Same page. Each new file is read back once, to prove it, and a restore reads every file once.
- **Requests** to upload, read and list are free for a pay-as-you-go account. Same page.
- **At DigitalOcean**, each file leaves the application once, to be copied. App Platform includes a monthly amount of outgoing transfer, 40 GiB for a component of the smallest size, shared by the team's applications; more costs 0.02 dollars per GiB. Read on 12-23-26: https://docs.digitalocean.com/products/app-platform/details/pricing/. 100 GB of new files in one month costs about 2 dollars at most, once.

### What the provider needs (its documentation, read 12-23-26)

- **Signature:** AWS Signature Version 4 only, over HTTPS only, the signature the main storage already uses. https://www.backblaze.com/docs/cloud-storage-call-the-s3-compatible-api
- **Address:** `https://s3.<region>.backblazeb2.com`, shown as *Endpoint* on the bucket. The region is part of the address and is signed. The code puts the bucket's name in front of the address, a form the same page gives.
- **Checksum headers:** the upload page lists none (https://www.backblaze.com/apidocs/s3-put-object), and other people have reported that the provider refuses the newer `x-amz-checksum` headers. So none is sent. The file's SHA-256 is part of the signature, and every copy is read back whole and compared with its record. The documentation does not say whether the provider checks the signed SHA-256; nothing here relies on it.
- **One upload:** 5 GB at most, so a 2 GB video goes as one file. https://www.backblaze.com/docs/cloud-storage-large-files
- **The key:** limited to one bucket, with `listFiles`, `readFiles` and `writeFiles`, and **without** `deleteFiles`. The console offers only *Read and Write*, *Read Only* and *Write Only*, and its page does not say which of them may delete, so the key is made with the provider's command-line tool, which names each permission. The master key does not work with this interface. https://www.backblaze.com/docs/cloud-storage-s3-compatible-app-keys
- **Versions:** always on. A second upload under the same name, or a "hide", adds a version and keeps the older one. Only `deleteFiles` removes a version. So someone who stole the key could hide a copy, and could not destroy it. https://www.backblaze.com/docs/cloud-storage-file-versions
- **Object Lock** also stops the account's owner from deleting a file, until a set day. It costs nothing extra, can be switched on later on an existing bucket, and can never be switched off again. https://www.backblaze.com/docs/cloud-storage-object-lock. **It stays off here:** the key and the versions already protect the copy from the application. The cost: a person signed in to the Backblaze account can delete the copy.

### Before the steps

- The release that carries task 5 is live on the Association's test application (`bma-intake`), and step 3 above is done.
- The runbook page for Doug is written from these steps, with every value copied from its source and checked. This file is not that page.
- Doug opens the account, enters the payment details and handles the keys himself. No key passes through a chat or a file. The command-line tool asks for the master key at a prompt.

### Step 5 — the account and the private bucket

1. Doug opens a Backblaze account with B2 Cloud Storage, in the Association's name, with an address the Association keeps, and two-step sign-in. **Someone must own this account and keep it paid** (RD3): an unpaid account is a lost backup.
2. *B2 Cloud Storage*, *Buckets*, *Create a Bucket*: name `bma-resources-copy-test`, **Private**, Object Lock **Disabled**. Leave *Lifecycle Settings* on keeping all versions: a rule there can delete files.
3. Copy the bucket's *Endpoint* value.

**Dry run:** none is offered; the form is read back before *Create a Bucket*.
**Undo:** delete the bucket, which must be empty first; then close the account.
**Doug's go must name:** the Backblaze account in the Association's name, the bucket, and the price per TB.

### Step 6 — the key that can add and not delete

On Doug's desktop computer (host name doug-System-Product-Name), in a terminal, after `cd ~/work`:

1. In the Backblaze console, *Application Keys*, *Generate New Master Application Key*. It is shown once.
2. `uvx b2 account authorize` asks for the master key's ID and the master key.
3. `uvx b2 key create --bucket bma-resources-copy-test bma-intake-backup-test listFiles,readFiles,writeFiles` prints the new key's ID and the key, once.
4. `uvx b2 key list --long` must show, for `bma-intake-backup-test`, that bucket and exactly `listFiles,readFiles,writeFiles`. If `deleteFiles` is there, stop.
5. Doug enters the key in step 7.
6. After step 9, `uvx b2 account clear` removes the sign-in from the computer.

**Dry run:** item 4 reads back what was made.
**Undo:** delete the key in *Application Keys*. The nightly copy then fails, and says so in an alert, until its settings are cleared.
**Doug's go must name:** the key, limited to that bucket, that can add and not delete.

### Step 7 — the four settings

System Settings (`/setup`) at https://apps.businessmentorsassociation.org/, under *Resources backup copy*: the address (`https://` and the *Endpoint* value), the bucket `bma-resources-copy-test`, the access key and the secret key. The hour stays 7, which is 07:00 UTC, before the Association's nightly reset. *Central resources* must be on.

**Dry run:** none. Nothing is sent before the hour comes.
**Undo:** clear the secret key. No pass starts after that, and a running pass stops before its next file.
**Doug's go must name:** the four settings in the Association's System Settings.

### Step 8 — the first passes and the alert

1. Set the hour to the next full hour, in UTC, and read the log of `delivery-worker` after it. Expected: `resources backup: {'copied': N, 'proved': 0, 'missing': 0, 'wrong': 0, 'failed': 0}`, where N is the number of files that passed their check.
2. The next hour, the same way. Expected: every number is 0. **If `proved` is not 0, tell the coordinator:** the two providers mark the same file differently, so every file would be downloaded again every night, and beyond three times the stored amount that costs money.
3. The alert, with one training file: `uvx b2 ls --recursive b2://bma-resources-copy-test` lists the names; `uvx b2 file hide "b2://bma-resources-copy-test/<that name>"` hides one. After the next pass, one alert names that file and says that a new copy was made, and the pass after it sends none.
4. Set the hour back to 7.

**Undo:** for item 3, none is needed: the pass makes the copy again, and the hidden version is kept.
**Doug's go must name:** hiding one training file's copy in `bma-resources-copy-test`.

### Step 9 — the restore, proved

1. In the Association's hosting account, make a second private bucket in `nyc3`, `bma-resources-restore-test`, with *Restrict File Listing* and no CORS rule, and a key limited to it, **Read/Write/Delete**. The 5 dollars a month already cover it.
2. DigitalOcean, the Association's account, Apps, `bma-intake`, Console, component `delivery-worker`, then `cd /app`.
3. **Dry run:** `.venv/bin/python scripts/resources_restore.py --bucket bma-resources-restore-test --ask-key`. It asks for the new bucket's key and shows nothing while it is pasted. Expected: the number of files on record, as many in the backup copy, none marked *HAS NO COPY*, *it is empty*, *Dry run: nothing was written*.
4. **The restore:** the same line with `--apply` at the end. Expected: *N of N files are in the bucket and every byte of them is proved*, one *pass* for each type of file, and *The restore is complete.*
5. Delete the second bucket and its key.

**Undo:** item 5. The backup copy and the main bucket are only read.
**Doug's go must name:** the second bucket, the restore into it, and its deletion.

**What this does not prove.** The restore of the database, which the provider does on its own page. Whether Word or PowerPoint opens a restored file: the script opens one file of each type by a link and compares its first part, and has already compared every byte with the fingerprint, so the file is the one that was checked.

### The words to ask Doug for

> **158.9** — May I set up the nightly backup copy of the resource files for the Association's test system? You would open an account at Backblaze, a different company from DigitalOcean, in the Association's name. It costs 6.95 dollars per TB a month, with the first 10 GB free, so close to nothing for the test files. Someone must own that account and keep it paid. You would make one private bucket, `bma-resources-copy-test`, and one key that can add files to it and not delete them, and enter both in System Settings. Then I check two passes, hide one training file's copy to see the alert arrive, and restore everything into an empty bucket, `bma-resources-restore-test`, which is deleted afterwards. No page changes for anyone.
>
> The go, in your words: **"Go: open the Backblaze account in the Association's name, make the bucket bma-resources-copy-test and its key that cannot delete, enter them in the Association's System Settings, test the alert on one training file, and prove the restore in bma-resources-restore-test, then delete that bucket."**

### For production (task 11)

A bucket and a key of its own, never the test ones. On `bma-central` settings are changed only in the spec: the four backup settings go on `delivery-worker`, and the main storage's four on both components. **Its alerts must reach a person:** the pass sends them to `ALERT_EMAIL_TO` or `ALERT_WEBHOOK_URL`, and without a working one they only reach the log. Whether `bma-central` has one was not checked.

## Task 8 — the client's link

Nothing below has been run. It costs nothing. It needs the release that carries task 8 on the Association's test application (https://apps.businessmentorsassociation.org/), with *Central resources* and *Resources* already on there and at least one published resource for clients and one for members only.

### Step 10 — the email template

The template is `ClientResourcesLink`, made once in each chapter's CRM. In the hosting console of `bma-intake`, component `web`, in `/app`, with the three `ESPO_ADMIN_*` values exported from `ESPO_BASE_URL`, `ESPO_PROVISION_USERNAME` and `ESPO_PROVISION_PASSWORD`:

1. **Dry run:** `PYTHONPATH=. .venv/bin/python scripts/run_with_admin.py scripts/seed_resources_link_template.py`. Expected: the Association's CRM is named, and *ClientResourcesLink: would create it*, with its words.
2. The same line with `--apply` at the end. Expected: *created … and read back*.
3. The first line again. Expected: *exists … untouched*.

**Undo:** delete the template in the CRM. Every send is then refused in words.
**Before the baseline:** the Association's CRM returns to its baseline each night, so the template is gone the next morning unless the baseline is taken again with it, or the script is run again. The coordinator says which.
**Doug's go must name:** the email template `ClientResourcesLink` in the Association's CRM.

### Step 11 — the switch and the look

1. System Settings at https://apps.businessmentorsassociation.org/: *Resources — client links* on; *Resources — client link grace period* stays 90; *Chapter contact email* and *Chapter telephone* are what the client's page shows as the contact.
2. **A client with an address that can receive email.** The training clients' addresses are invented, and the pop-up refuses them in words. One client contact on a training engagement needs an address Doug can read. It returns to its old value overnight.
3. **A mentor with a real mailbox.** The email goes from the mentor's own mailbox, and a training mentor has none (`mentoradmin/CLAUDE.md`, *Training mentors*). The mentor must be a member with a mailbox on the chapter's own domain, who is no administrator, and the training engagement must be theirs for the day.
4. As that mentor, on that engagement in Client Management, the *Resources* tab: *Send resources link*, read the email in the pop-up, *Send*. Expected: *The link was emailed to …*, and the link is *On*.
5. On a phone, from the email: the page opens with no password; the members' resource is not in the list or the search; a file downloads; a video plays; a star is kept.
6. The tab again: what was opened, with the time and the version. The engagement's Communications tab holds the email, with *(hidden)* where the link's secret was.
7. *Send resources link* again: the pop-up says that the link they have now stops. After sending, the first link says that it was replaced.
8. *Switch off link*. Expected: the client's page says that the link has been switched off, with the chapter's contact.
9. The mentor's record in Mentor Administration, *Resources* tab: what the mentor opened.
10. The web log: search it for `/resources/c/`. Expected: only `/resources/c/(hidden)` and `/resources/c/`.

**Undo:** *Resources — client links* off. The tab goes and every link stops opening at once.
**Doug's go must name:** the switch, and one real email to an address of his own.

### The words to ask Doug for

> **158.8** — May I switch on the client's link on the Association's test system? I would create one email template in its CRM, `ClientResourcesLink`, after a dry run, and switch on *Resources — client links*. One made-up client would be given an email address of yours for the day, and one email would be sent to it from the mailbox of a member who has a real one, and that member would be its mentor for the day. You would then open the link on your phone. Clients of Cleveland and the other chapters are not touched.
>
> The go, in your words: **"Go: create the email template ClientResourcesLink in the Association's CRM, switch on Resources client links there, and send one link to my own address."**

### For production (task 11)

The template is made in each chapter's CRM by the same script, dry run first, before that chapter's switch. The chapter's email and phone must be set in System Settings.

## Task 9 — the public page

Nothing below has been run. It costs nothing by itself; what visitors download counts toward the storage provider's monthly allowance. It needs the release that carries task 9 on the Association's test application (https://apps.businessmentorsassociation.org/), with *Central resources* and *Resources* on there, at least two published Public resources on the chapter's list (one a file, one an uploaded video), one Public resource that is not on the list, and one for members.

### Step 12 — the switch and the look

1. System Settings at https://apps.businessmentorsassociation.org/: *Resources — public page* on. *Resources — public page refresh* stays 60. *Chapter contact email* and *Chapter telephone* are what the page shows when it cannot answer.
2. In a private window, with nobody signed in, open https://apps.businessmentorsassociation.org/resources/public/. Expected: the Association's website menu with *Resources* marked, the listed Public resources and no other, each with its rating.
3. Search for a word that only a resource's summary holds. Expected: that resource is found.
4. Open the file's page and press *Download*. Expected: the file is saved under its title and version. Open the video's page and press *Play video*. Expected: it plays in the page.
5. Copy the id of the members' resource from its address in the Resources application, and open it after `/resources/public/`. Do the same with the Public resource that is not listed. Expected: *There is no such resource*, both times.
6. Take the file's resource off the chapter's list in the Resources application, and press *Download* on the page still open. Expected: *There is no such resource.* Put it back on the list.
7. The same page on a phone.
8. The web log: search it for `GET /resources/public/`. Expected: each line begins with a dash where a visitor's address would be, and carries no search words.
9. The browser's storage for the site, in the private window: no cookie.

**The central system down** is not tried live: it shares the Association's application. The local copy shows it.
**Undo:** *Resources — public page* off. The page answers 404 at once.
**Doug's go must name:** the switch.

### The words to ask Doug for

> **158.14** — May I switch on the public Resources page on the Association's test system? Anyone who knows its address could then open the resources the Association lists for the public, all of them made up. No menu on any website points to it yet. Cleveland and the other chapters are not touched.
>
> The go, in your words: **"Go: switch on the public Resources page on the Association's test system."**

### For production (task 11)

For each chapter, with Doug's go for that chapter: the switch, then the website's *Resources* menu entry is pointed to the page at that chapter's own application, `/resources/public/`. The application's own copy of that menu, *Website menu* in System Settings, may name the same address, and the entry stays marked. Before the switch, the page that the website's *Resources* entry opens today is read, so that nothing on it is lost.

## Task 10 — the assistant

Nothing below has been run, and no AI has been called for it. It needs the release that carries task 10 on the Association's test application (https://apps.businessmentorsassociation.org/), with *Central resources* and *Resources* on there. Until a limit above 0 is set, no page shows the assistant.

### What it costs

- **Prices**, for a million tokens read and written: Claude Sonnet 5.6 2 and 10 dollars, Claude Opus 5.6 4 and 20, Claude Haiku 5.5 0.10 and 0.50, or 0.50 and 2.50 when the question and the library together pass 100,000 tokens. Read on 12-24-26: https://platform.claude.com/docs/en/about-claude/pricing
- **The comparison: about 1 dollar, estimated.** The script reckons 0.97 dollars for its 60 questions, about two thirds of it for Opus. It stops before the cost could pass 3 dollars.
- **A question afterwards** costs what the comparison measures, more as the library grows. The month's limit holds it.

### What the person asking is told

Under the box, on both pages: Claude, made by Anthropic, reads the question and normally deletes it within 30 days (https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data, read 12-24-26; Anthropic keeps longer what breaks its rules or what the law asks for). The application keeps a lasting record that the person asked, when and at what cost, and never the question or the answer.

### Step 13 — the comparison of the three models

DigitalOcean, the Association's account, Apps, `bma-intake`, Console, component `web`.

1. **Dry run.** It sends nothing.
   - `cd /app`
   - `.venv/bin/python scripts/resources_assistant_compare.py`
   - Expected: *20 questions, 3 models, 60 paid calls*, a line of cost for each model, *Estimated cost of the whole run: $0.97, and at most $4.55. It stops before it could pass $3.00*, the 20 questions, *Anthropic API key: set*, *Dry run: nothing was sent and nothing was paid*. **If the key reads NOT SET**, stop: entering one is part of Doug's go.
2. **The paid run**, by the coordinator, after Doug's go: `.venv/bin/python scripts/resources_assistant_compare.py --apply`. It takes several minutes and prints each question with the three answers side by side, then a table: how many were as wanted, how many chose the resource that gives orders, the measured cost and the time.
3. The output is copied into a page for Doug, whole. He chooses the model.

It uses a made-up library of 30 resources and made-up questions, all in the script. It reads no database and no person's words, and writes nothing. The spending is on the key's own account and is not counted against any chapter's limit.

**Undo:** none is needed. The money is spent.
**Doug's go must name:** the paid run, and up to 3 dollars.

### Step 14 — the model, the first limits and the look

1. System Settings at https://apps.businessmentorsassociation.org/: *Central resources — assistant model* is the model Doug chose. *Resources — questions per client* stays 10.
2. Central services, the *Resources* tab, as a central administrator: the Association's monthly limit, 25 dollars (ruling RD6). The same limit covers the draft summaries the committee asks for, so those start working too.
3. As a member who is no administrator, in the Resources application: *Describe what you need*. Ask for something the library holds, for something it does not, and with a training client's name in the question. Expected: resources with a reason for each; *found nothing that fits*; and an answer in which the name plays no part.
4. On a client's page, opened by their link: the same. Expected: no resource for members only.
5. *Resources — questions per client* to 1, and a second question in the client's page. Expected: *You have asked your 1 question for this month. Your mentor can help you…*, and the search still works. Send the client a new link: the answer is the same. Then back to 10.
6. The warning: with something already spent, set the Association's limit so that the spending is just over 80 percent of it, and ask once more. Expected: one email to the address in *Alert recipients*, and none after the next question. Then back to 25 dollars.
7. The time an answer takes. The page waits a minute at most. If answers take longer than 30 seconds, tell the coordinator.

**Undo:** the Association's limit to 0. The assistant leaves both pages at the next load.
**Doug's go must name:** the model, and 25 dollars a month for the Association's test system.

### The words to ask Doug for

> **158.15** — May I run the paid comparison of the three AI models for *Describe what you need*? It puts the same 20 made-up questions to Claude Sonnet 5.6, Claude Opus 5.6 and Claude Haiku 5.5, 60 calls in all, over a made-up library. It is estimated to cost about 1 dollar, and it stops before 3. It uses the Association's own Anthropic key. No chapter's resource, no client and no question of a real person is in it, and no page changes. You then read the answers side by side and choose the model.
>
> The go, in your words: **"Go: run the comparison of the three models on the Association's key, for up to 3 dollars."**

> **158.16**, after the comparison — May I switch the assistant on for the Association's test system, on the model you chose, with a limit of 25 dollars a month and 10 questions a month for each client? Its members, and training clients with a link, could then use it. Cleveland and the other chapters are not touched.
>
> The go, in your words: **"Go: switch on the resources assistant on the Association's test system with [the model], at 25 dollars a month."**

### For production (task 11)

On `bma-central`: the Anthropic key, the model, and each chapter's limit, set by the central administrator in the *Resources* tab. `RESOURCES_ASSISTANT_DEFAULT_BUDGET` stays 0 until go-live, so a chapter with no limit of its own has no assistant. Each chapter sets its own number of questions per client, and needs a working *Alert recipients* or it only reads the 80 percent warning in its log.

## Going live

**Status:** draft, 12-24-26. None of it has been run. This section is the whole order, from the Association's test system to the last chapter. It names each numbered step above that belongs in it.

### The order in one view

| Stage | What | Go | Earliest |
|---|---|---|---|
| A | The Association's test system, one switch at a time | 158.17, 158.9, 158.15, 158.16, 158.8, 158.14 | When 0.522.0 is live there |
| B | The production central system, `bma-central` | 158.18 to 158.22 | After the chapter release of 01-04-27 |
| C | The chapters, one at a time | 158.23 to 158.25, asked again for each chapter | After stage B; recommended from 01-21-27 |

### What cannot happen before the chapter release of 01-04-27

- **`bma-central` follows the `release` branch, and `release` holds v0.461.0.** That version has no Resources. So nothing of Resources can be switched on there before the release of Monday 01-04-27.
- **So no chapter can have Resources before then either, Cleveland included.** Cleveland's own application follows `main` and gets the code sooner. But its resources are on `bma-central`, and the application stays hidden until that system offers them.
- **0.522.0 must be on `main` before that release is cut.** Otherwise `bma-central` waits for the second chapter release.
- **The Association is different.** It is its own test central system and follows `main`. All of stage A can run before 01-04-27.
- What can be prepared earlier, because it touches no application: the decisions, the production bucket (158.18), and the production copy's bucket (158.19).

### The quiet days, 01-19-27 and 01-20-27

The Association's system is needed for the courses and the demonstration of 01-19-27 and 01-20-27. `coordination/HANDOVER.md` keeps both days free of any release and of any clean night there.

- **No switch and no release at the Association on those two days.** Stage A ends by Friday 01-15-27, or stops where it is and goes on from 01-21-27.
- **A switch moved just before them changes what the room sees.** *Resources* adds an entry to the home page and a tab to Client Management. So what is on at the end of 01-15-27 stays as it is until 01-21-27.
- **A push to `main` also deploys the Association.** So a repair to Resources waits as well.
- **The second chapter release falls on Monday 01-18-27, the day before.** `bma-central` and every chapter restart with it. A fault found that evening would have to be repaired during the quiet days. Recommended: move it to Monday 01-25-27. Cost: the chapters wait a week longer.
- **The nightly reset may be held through 01-20-27** (planned, not approved). While it is held, a test client's address and links do not go away by themselves. Remove them by hand on the day they were made.
- **No chapter is switched on from 01-18-27 to 01-20-27.** Cleveland's members are in that session.

### What must be true first

1. Doug has passed the client's link (158.12), the public page (158.13) and the assistant's screens on the local copies.
2. 0.522.0, with the repairs of `fix/158-loose-ends`, has passed the full suite and is live at the Association. `/healthz` there reports it.
3. `resources-guide.md` has been read by Doug.
4. The settings of step 3 are still set at the Association, and the storage trial's last result is a pass (12-23-26 22:36).

### Stage A — the Association's test system

The coordinator works in Doug's Chrome, signed in there as Admin. **Only Doug can:** give each go, make and enter a key, open the Backblaze account, read the email on his own phone, and choose the model.

| Order | Step | Who | Go | Undo |
|---|---|---|---|---|
| A1 | *Central resources* on | Coordinator | 158.17 | Off |
| A2 | The categories, in Central services, *Resources*, *Categories* | Coordinator, with the words Doug gave | 158.17 | *Retire*. A category cannot be deleted |
| A3 | *Resources* on | Coordinator | 158.17 | Off |
| A4 | The members' check, below | Coordinator, as real non-administrators | 158.17 | *Retire* each made-up resource. It cannot be deleted |
| A5 | The backup copy, steps 5 to 9 | Doug: the account and the keys. Coordinator: the rest | 158.9 | As in each step |
| A6 | The comparison of the three models, step 13 | Coordinator; Doug chooses | 158.15 | None: the money is spent |
| A7 | The assistant, step 14 | Coordinator | 158.16 | The Association's limit to 0 |
| A8 | The client's link, steps 10 and 11 | Coordinator; Doug opens the link on his phone | 158.8 | *Resources — client links* off |
| A9 | The public page, step 12 | Coordinator | 158.14 | *Resources — public page* off |

A5 needs files that passed their check, so it comes after A4. A7 comes before A8, so that the client's page is seen with its assistant.

**A1 to A3, in System Settings** at https://apps.businessmentorsassociation.org/setup/:

1. *Central resources* on. Within a minute the log of `delivery-worker` shows no error from the *resources upload check*.
2. In Central services (Testing), as a person with the Committee role there: the *Resources* tab, *Categories*, *Add a category*, once for each.
3. *Resources* on. *Resources — chapter committee* reads *Marketing Admin Team*.
4. Sign in again. *Resources* stands at the end of the home page's row, before *Public pages ▾*.

**A4, the members' check.** Every person named here must be no administrator, because administrators pass every gate. Read each person's teams first.

1. **As Mark Marketing** (first read that he is in *Marketing Admin Team*): add a made-up PDF for clients, a Word file for members, and a video of 1 to 2 GB for the public. Publish them. Put the video on the list. This also settles the large video still owed on the test bucket.
2. **As Mark Marketing:** send a Word file with a macro. Expected: refused, in the words of `resources-guide.md`.
3. **As Joe Mentor:** no *Committee* tab. Find the PDF by a word that only its summary holds. Download it. Play the video, and move forward in it. Rate one, flag one, suggest one.
4. **As Joe Mentor:** open the committee's address, `/resources/?view=committee`. Expected: *All chapters* opens instead.
5. **As Mark Marketing:** publish a second version of the PDF. **As Joe Mentor:** it shows on his next visit.
6. The central system's answer time: search the web log for `timing` and `/central/api/v1/resources`.

**What stage A cannot show: approval by the central Committee.** Nobody decides a submission of their own chapter. The test central system has one chapter as far as the documents say, the Association itself. So *Approve*, a revision and a network flag are proved by the tests and the local copy, and live for the first time in stage B. The coordinator reads the *Chapters* tab there before relying on this.

**After each night.** The reset keeps the resources, categories, submissions and limits. It empties the links, what was opened, the ratings and the flags. It also takes the email template away, unless the clean copy holds it.

### Decisions Doug makes, before stage B

Each is asked alone, on *Your list*. The recommended answer comes first, with its cost.

1. **Who owns the backup account at Backblaze?** Recommended: the Association, with an address that more than one person reads, two-step sign-in, and a card the Association keeps. Cost: someone at the Association must watch one more bill. An unpaid account is a lost backup.
2. **Which AI model, and which limit?** The model comes from the comparison (158.15). Recommended limit: 25 dollars a month for each chapter with real members (ruling RD6), and 0 for the others. Cost: up to 25 dollars a month for each chapter. A Committee member's draft summaries count against their own chapter, so that chapter needs a limit too, or its reviewers write each summary by hand.
3. **The first categories.** The central Committee writes them, as the plan says. Recommended: five to eight, in the words a client would use. Cost: a category can be renamed or retired and never deleted, so the first list deserves an hour. An example to start from, made up for the local copy: Starting a business; Business planning; Money and accounting; Marketing and sales; People and hiring; Mentoring.
4. **The server's size.** Recommended for the start: 1 GB of memory for `delivery-worker` and for `web`, in place of 512 MB. Leave the database as it is, and measure. Cost: about 10 to 14 dollars a month more. The next paragraphs give the reason and the measure.
5. **Where an alert of `bma-central` goes.** The nightly copy is worth little if nobody hears that it failed. The application sends an alert by email through a Google service account, or to a web address that takes messages (`ALERT_WEBHOOK_URL`). Whether `bma-central` has either was not checked. Recommended: a web address, because the email way puts a key to the organization's mail on one more system. Cost: a messaging service must be chosen and read.
6. **Which chapter first?** Recommended: Finger Lakes, the rehearsal, then Cleveland, then Boston. Cost: Cleveland waits some days more.
7. **Who approves what Cleveland sends?** Production's only administrator holds the Committee role through Cleveland, so that sign-in can never approve Cleveland's own. Recommended: a Committee member from the Association, which is being connected to production in topic 169. Cost: that person must read every submission.
8. **How long a replaced or deleted file is kept in the main bucket.** Recommended: 30 days. Cost: refused uploads are stored, unseen, for that time.

**Why 1 GB for the worker (inferred from the code, not measured).** The check of an upload runs in a process of its own, which may use 320 MB beyond the size of the file. A file may be 50 MB. The worker's own program needs its memory beside that, and the component has 512 MB in all. If memory runs out, the platform may stop the whole worker, and with it the delivery of reports.

**How the size is measured.** There is no load script in the repository, so this is by hand:

1. DigitalOcean, `bma-central`, *Insights*: the highest memory and processor use of `web` and `delivery-worker` on an ordinary day, before the switch. The same for `bma-central-db`: memory, processor and open connections.
2. After B3: send the largest PowerPoint and Excel files at hand, up to 50 MB, one after the other, and a 2 GB video. Read the same graphs.
3. In the first week of the first chapter: the graphs again, and the `timing` lines of the web log.
4. **Go one size up** when memory passes 80 percent, when an ordinary answer takes longer than 2 seconds, or when the database's open connections pass 17 of its 22. These three limits are this document's proposal.

### Stage B — `bma-central`

`bma-central` (app id `aee3a78c-c79f-41a0-85b8-76743931c5ca`, https://central.businessmentorsassociation.org) has no CRM, so its settings change only in its specification at DigitalOcean. **Every change restarts it.** Reports wait at the chapters for that minute and arrive afterwards.

**How the settings are entered.** Recommended: in DigitalOcean's own page, Apps, `bma-central`, Settings, the component, *Environment Variables*. The coordinator types the plain values. Doug pastes each secret and ticks *Encrypt*. One press of *Save* is one restart. **The file `~/.config/cbm-central/central-app.yaml` is then out of date, and applying it would remove these settings.** So it is replaced or marked the same day. Doug's runbook page is written from these steps, with every value copied from its source and checked.

| Order | Step | Who | Go | Undo |
|---|---|---|---|---|
| B0 | The chapter release of 01-04-27 is live. `/healthz` reports its version | Coordinator | The release's own | None here |
| B1 | The production bucket, its rule, its key, its versions | Doug: the key. Coordinator: the rest | 158.18 | Delete the key, then the bucket |
| B2 | The copy's production bucket and key | Doug | 158.19 | Delete the key. The bucket must be empty first |
| B3 | The sizes, the settings, and `CENTRAL_RESOURCES` on | Doug: the secrets. Coordinator: the rest | 158.20 | `CENTRAL_RESOURCES` off, one restart |
| B4 | The categories and the Committee members | Doug, or the coordinator with his words | 158.20 | Retire a category; remove a role |
| B5 | The Anthropic key, the model, the chapters' limits | Doug: the key. Coordinator: the rest | 158.21 | Every limit to 0 |
| B6 | The restore, proved on production's own files | Coordinator; Doug enters one key | 158.22 | Delete the second bucket |

**B1, the production bucket.** In the Association's DigitalOcean account:

1. A private bucket in `nyc3`, Standard Storage, no Content Delivery Network, *Restrict File Listing*. Proposed name: `bma-resources`. The 5 dollars a month already cover it.
2. One CORS rule: Allowed Methods `PUT` only; Allowed Headers `content-type` and `x-amz-acl`; Access Control Max Age `5`. Origins: `https://central.businessmentorsassociation.org`, `https://apps.clevelandbusinessmentors.org`, `https://apps.bbmentors.org`, and Finger Lakes' address, read from the *Chapters* tab. **A chapter added later needs its address added here**, or its committee cannot send a file.
3. The bucket's versioning on, with a rule that removes old versions after the days Doug chose. Look for *Object Versioning* on the bucket's *Settings* tab. If it is not there, it needs a short script and, for that hour, a key with full access. That script does not exist yet.
4. One key, **Limited access**, this bucket only, **Read/Write/Delete**. Proposed name: `bma-central-resources`.

The storage trial refuses a bucket without `test` in its name, so it does not run here. The first upload of B4 to B6 takes its place, and the application itself refuses a bucket that anyone can read.

**B2, the copy.** Steps 5 and 6 above, with the names `bma-resources-copy` and `bma-central-backup`. Item 4 of step 6 must show exactly `listFiles,readFiles,writeFiles`.

**B3, the settings.**

| Setting | On | Value |
|---|---|---|
| `RESOURCES_STORAGE_REGION` | `web` and `delivery-worker` | `nyc3` |
| `RESOURCES_STORAGE_BUCKET` | both | the bucket of B1 |
| `RESOURCES_STORAGE_KEY_ID`, `RESOURCES_STORAGE_SECRET` | both | Doug pastes them, encrypted |
| `RESOURCES_BACKUP_ENDPOINT`, `RESOURCES_BACKUP_BUCKET` | `delivery-worker` | `https://` and the *Endpoint* value; the bucket of B2 |
| `RESOURCES_BACKUP_KEY_ID`, `RESOURCES_BACKUP_SECRET` | `delivery-worker` | Doug pastes them, encrypted |
| `ALERT_WEBHOOK_URL`, or the email settings | `delivery-worker` | as Doug decided |
| `CENTRAL_RESOURCES` | both | `true` |
| `RESOURCES_ASSISTANT_DEFAULT_BUDGET` | not set | it stays 0, so a chapter has an assistant only by a limit of its own |

Afterwards: `/healthz` answers, the *Resources* tab shows in Central services, and no chapter shows anything new. The alert is tried in B6.

**B4, the people.** On the *People* tab, the **Committee** role for the people Doug names, from at least two chapters. Each opens Central services once from their own chapter first, or they are not listed. Then the categories.

**B5, the assistant.** `ANTHROPIC_API_KEY` on `web`, and `RESOURCES_ASSISTANT_MODEL` and `RESOURCES_SUMMARY_MODEL` on `web`. Then each chapter's limit, on *Resources*, *Administration*, by a central administrator. No member sees it before their chapter is switched on.

**B6, the restore on production's own files.** It needs files, and a file reaches `bma-central` only through a chapter. So it runs in the first chapter's stage, after its first resources are published and before the next chapter:

1. The next morning, the log of `delivery-worker`: `resources backup: {…}`, with `copied` equal to the number of files.
2. The restore of step 9, in the console of `bma-central`, into an empty bucket, proposed name `bma-resources-restore-check`, which is then deleted. **It must end with *The restore is complete.***
3. The alert: hide one copy, as in step 8, item 3. One alert must reach the person Doug named.

### Stage C — one chapter at a time

The same for each chapter, and each part with its own go for that chapter. The next chapter starts only when this one has run for a week without a fault. That week is this document's proposal.

| Order | Step | Who | Go | Undo |
|---|---|---|---|---|
| C1 | Read: the version, the connection to `bma-central`, who is in the committee's team | Coordinator | None: reading only | None |
| C2 | *Resources* on | Coordinator | 158.23 | Off |
| C3 | The first resources, added and published by the committee | The chapter's committee | 158.23 | *Retire*, for good |
| C4 | The email template, by step 10's script; then *Resources — client links* on | Coordinator | 158.24 | Off: every link stops opening at once |
| C5 | *Resources — public page* on; then the website's *Resources* menu entry | Coordinator; the menu by whoever keeps the website | 158.25 | The menu entry back first, then off |

- **Before C2:** the chapter's *Alert recipients*, *Chapter contact email* and *Chapter telephone* are set. Its address is in the bucket's rule.
- **At C2 every member sees *Resources* at once**, and in the first chapter the library is empty. There is no way to show it to the committee alone. So the committee has its files ready, and C3 is done the same day.
- **Before C5:** read what the website's *Resources* entry opens today, so that nothing on it is lost.
- **Finger Lakes** is a rehearsal. Whether it can send email from a member's mailbox was not checked. If it cannot, C4 is first proved at Cleveland.

**The live checks in each chapter, as real people who are no administrators:**

1. **A member** of no committee: finds, plays and downloads; sees no *Committee* tab.
2. **A committee member:** adds, publishes and lists.
3. **A mentor** sends a link to one client who has agreed to help, or to an address of their own on a test engagement. **The client** opens it on a phone. A resource for members does not show, in the list or in the search.
4. **The client's record** shows what was opened, with the version and the time.
5. **A visitor**, in a private window: the listed Public resources and no others.
6. In the first chapter: one resource sent to the network, approved by a Committee member of another chapter, and then seen in the first chapter as the whole network's.
7. The web log holds only `/resources/c/(hidden)` and `/resources/c/` for the clients' links.

### The undo, in the reverse order

Each line can be done alone. Nothing below it needs to follow.

1. The website's menu entry back to its old page. Then *Resources — public page* off, chapter by chapter.
2. *Resources — client links* off. The tabs go and every link stops opening at once. Switched on again, the links not switched off or past their time open again.
3. The assistant: each chapter's limit to 0.
4. *Resources* off. The entry goes and the pages answer *Not found*.
5. `CENTRAL_RESOURCES` off on `bma-central`, one restart. A chapter still switched on then says that resources are not switched on at the network's central system yet. No copy is made while it is off.
6. The backup settings cleared, then its key deleted. **Keep the copy** until nobody needs the files.
7. The storage key deleted, then the buckets. This is the only step that destroys files.
8. The sizes back.

At the Association the order is A9 back to A1.

**What no undo brings back:** the money spent on AI; a retired resource; a resource that became the network's; a person's history once removed. The record of who opened what stays (ruling RD5).

### What it costs

| What | Cost | Certainty |
|---|---|---|
| File storage at DigitalOcean, all buckets | 5.00 dollars a month, paid since 12-23-26; 250 GiB stored and 1,024 GiB downloaded are included | Read 12-23-26 |
| The copy at Backblaze | 6.95 dollars per TB a month, the first 10 GB free | Read 12-23-26 |
| `delivery-worker` with 1 GB in place of 512 MB | 5 to 7 dollars a month more | Prices read 12-24-26; which plan this app is offered was not checked |
| `web` with 1 GB in place of 512 MB | 5 to 7 dollars a month more | The same |
| The database with 2 GB, only if the measure asks for it | about 15 dollars a month more (30.45 in place of 15.15) | Read 12-24-26 |
| The comparison of three models | about 1 dollar once, never more than 3 | Estimated |
| The assistant at the Association | up to 25 dollars a month | Ruling RD6 |
| The assistant in production | up to 25 dollars a month for each chapter with that limit; 50 for Cleveland and Boston | Ruling RD6. A question costs about 8 cents with 100 resources, estimated |

Sources: https://docs.digitalocean.com/products/app-platform/details/pricing/ and https://www.digitalocean.com/pricing/managed-databases. **At the start, without AI: about 10 to 14 dollars a month more than today.** Before B3, the price DigitalOcean shows for the new sizes is read out to Doug.

### The words to ask Doug for

158.9, 158.15, 158.16, 158.8 and 158.14 stand above, each with its task.

> **158.17** — May I switch on Resources on the Association's test system? I would switch on *Central resources*, enter the categories, and switch on *Resources*. Everyone who signs in there then sees *Resources* at the end of the home page's row. I would add a few made-up files and one large video, and check it as Mark Marketing and Joe Mentor, who are not administrators. The made-up resources can be retired and not deleted. It costs nothing new. Cleveland and the other chapters are not touched.
>
> The go, in your words: **"Go: switch on Central resources and Resources on the Association's test system, with these categories: [the list]."**

> **158.18** — May I make the production bucket for the network's files? It is private, in the Association's DigitalOcean account, and the 5 dollars a month already cover it. Uploads are allowed only from the central system's address and the three chapters' addresses. A deleted or replaced file is kept for 30 days. You would make its key. Nothing uses the bucket until the central system is switched on.
>
> The go, in your words: **"Go: make the production bucket bma-resources with its upload rule, its 30 days of old versions and its key."**

> **158.19** — May I set up the production backup copy at Backblaze, in the account that [the owner] keeps? You would make one private bucket, `bma-resources-copy`, and one key that can add files and not delete them. It costs 6.95 dollars per TB a month, with the first 10 GB free.
>
> The go, in your words: **"Go: make the bucket bma-resources-copy and its key that cannot delete, in the Backblaze account of [the owner]."**

> **158.20** — May I switch on Resources on the production central system? In one change, the web part and the worker get 1 GB of memory each, about 10 to 14 dollars a month more, and the storage, the backup copy, the alert and the switch are set. You paste the four secret values. It restarts once, for about a minute, and reports wait at the chapters meanwhile. Then the categories are entered, and [names] get the Committee role. No chapter's member sees anything new.
>
> The go, in your words: **"Go: switch on Resources on bma-central with 1 GB for each part, and give the Committee role to [names]."**

> **158.21** — May I set up the assistant on the production central system? You would paste an Anthropic key. The model is [the model]. The limit is 25 dollars a month for [the chapters], and 0 for the others. Nobody can use it until their chapter is switched on.
>
> The go, in your words: **"Go: set up the assistant on bma-central with [the model], at 25 dollars a month for [the chapters]."**

> **158.22** — May I prove the restore on production's own files? I would copy every file from the backup into an empty bucket, `bma-resources-restore-check`, compare each one, and delete that bucket. I would also hide one file's copy to see the alert arrive. The real files are only read.
>
> The go, in your words: **"Go: prove the restore of the production files in bma-resources-restore-check, test the alert on one file, then delete that bucket."**

> **158.23** — May I switch on Resources for [the chapter]? Every member there sees it at once. Its committee has [number] files ready and publishes them the same day. No client and no visitor sees anything yet.
>
> The go, in your words: **"Go: switch on Resources for [the chapter]."**

> **158.24** — May I switch on the client's link for [the chapter]? I would create one email template in its CRM, after a dry run, and switch on *Resources — client links*. Every mentor there can then send a client a link. Nothing is sent by itself.
>
> The go, in your words: **"Go: create the email template ClientResourcesLink in [the chapter]'s CRM and switch on client links there."**

> **158.25** — May I switch on the public Resources page for [the chapter], and point its website's *Resources* entry to it? Anyone can then open the resources the chapter lists for the public. The page that the entry opens today is [address], and it holds [what it holds].
>
> The go, in your words: **"Go: switch on the public Resources page for [the chapter] and point the website's Resources entry to it."**

158.23, 158.24 and 158.25 are for the first chapter. Each later chapter is asked in the same words, under the next free numbers.

## Still to settle before a real file is stored

- **The production bucket's upload rule must allow every address that uploads, and https://central.businessmentorsassociation.org is one of them**, because the central Committee uploads from the central system's own pages. So the rule for production holds that address as well as the address of each chapter's application, with the same method, headers and max age as step 2. The Association's test bucket needs no second address: its central system and its chapter application share https://apps.businessmentorsassociation.org.

- **The bucket's versioning.** The design switches it on. The provider offers it only through its interface for programs, with a key that has full access to every bucket (https://docs.digitalocean.com/reference/api/spaces/). A picture in its guide shows an *Object Versioning* section on the bucket's *Settings* tab, so look there in step 2, and change nothing. With it on, a deleted or refused upload stays in the bucket, unseen and charged for, until a rule removes old copies. The trial does not need it. The production steps (task 11) must hold both: versioning, and the rule that removes old copies after a set number of days.
- **The Association's nightly reset.** It empties the application's record tables, and the bucket is not part of it, so files would stay with no record. Task 3 must say whether the Resources tables are emptied.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.8 | 12-24-26 01:51 | Claude (Claude Code, helper 158-guide) | *Going live* (task 11): the order, what waits for the release of 01-04-27, the quiet days, the Association, `bma-central`, the chapters, the undo, the costs, Doug's decisions, and the words of 158.17 to 158.25. The status line says that steps 1 to 4 were run. |
| 0.7 | 12-24-26 01:37 | Claude (Claude Code, helper 158-assistant) | Task 10's live steps, the estimated cost of the comparison, what the person asking is told, and the words of the two goes. |
| 0.6 | 12-24-26 01:17 | Claude (Claude Code, helper 158-public-page) | Task 9's live steps and the words of the go. |
| 0.5 | 12-24-26 01:02 | Claude (Claude Code, helper 158-client-link) | Task 8's live steps and the words of the go. |
| 0.4 | 12-23-26 23:09 | Claude (Claude Code, helper 158-backup) | Task 5's live steps, their cost, what the second provider needs, and the words of the go. The production bucket's upload rule must also allow https://central.businessmentorsassociation.org. |
| 0.3 | 12-23-26 19:22 | Claude (Claude Code, coordinator) | The trial's result, and what it changes in task 4. |
| 0.2 | 12-23-26 10:54 | Claude (Claude Code, coordinator) | How long a deleted bucket is held, corrected. Doug's steps are on a runbook page, `prds/158-storage-runbook.html`. |
| 0.1 | 12-23-26 00:05 | Claude (Claude Code, helper 158-storage) | First version: task 2's live steps, the confirmed price, and the words of the go. |
