# 156 — The training mail domain, the training Constant Contact account and what the four courses need

Last Updated: 12-22-26 13:07 · Revision 0.1 — change log at the end.

A proposal for Doug. Nothing here is built, bought, created or switched. It serves topic 156 (three Marketing courses) and topic 157 (Submission Admin).

## What Doug should know first

1. **The Association's system was already connected to a Constant Contact account, and was copying to it every night.** The database read of 12-16-26 found a connection made 12-05-26 and a push at 07:15 UTC that morning (`prds/142-association-baseline/server-and-database-read-12-16-26.md`, line 132). `OPEN-ITEMS.md` item 131 records *Campaign list copies* switched on 12-14-26. The kickoff says it is never to be switched on before the training account is connected, so that condition is probably already broken. The account is very likely the real one, signed in as `admin@mentorsassociation.org` (`MAILING-SETUP.md`, "The Business Mentors Association"): inferred, because a Constant Contact application is private to the person who made it. Section A0 is the check.
2. **No exception is needed to send to a real training domain.** The guard refuses only the sandbox domain, `bma.test`, and its subdomains (`core/sandbox_addresses.py`, line 38). Every other address is sendable today, run and confirmed for `bma-training.org`. What is missing is the opposite: a limit that keeps every other address **out** of the training Constant Contact account. Section B designs that.
3. **A trainee cannot sign in to Constant Contact alone.** Constant Contact requires a second factor of every user, by text, voice call or authenticator application, never by email, and asks for it on every new browser. Trainees share one sign-in on their own computers, so each would need a code from a telephone they do not hold. Section 3 of the email course cannot run as written (decision 3).
4. **Archiving the training mail in the shared mailbox would hide it from the application.** The poller reads only `in:inbox`. Section D gives a filter that works now.
5. **`Hiring Your First Employee` is in the past in the present clean copy**, so nobody can register for it. The seeder must move it.

Words used here. The **training mail domain** is the new real domain whose mail lands in one inbox. The **sandbox domain** is `bma.test`, which can never receive mail. The **limit** is the new rule of section B.

The four course drafts were read in full on 12-22-26, with the docs tools. The brief says five; the two kickoffs link four.

## A. The domain, the inbox and the Constant Contact account

### Recommendation

**The domain: `bma-training.org`, registered at Cloudflare.** It is short, says what it is, and uses the short name the training system already has in `bma.test`. Not registered on 12-22-26: `whois` answered "Domain not found" and the .org registry's own lookup answered 404. **Cost:** $8.50 for the first year and $11.20 a year after, prices checked 12-01-26 by [CostGoat](https://costgoat.com/compare/domains/org), a third party; Cloudflare's own page gives no figure. Both of the Association's domains already use Cloudflare's name servers. A drawback to accept: "BMA" is also the British Medical Association's short name, and `bmatraining.com` belongs to someone else. `businessmentorstraining.org` was also free, and is longer to type.

**The inbox: one Fastmail account, Individual plan.** $6 a month, or $60 for twelve months, custom domain included ([Fastmail pricing](https://www.fastmail.com/pricing/), read 12-22-26). The reason is course 157. Each trainee writes **from** an address of their own, such as `riley.js@bma-training.org`. Fastmail lets the writer type any From address on a catch-all domain ([catch-all aliases](https://www.fastmail.com/help/articles/1500000277942)). Gmail needs each address added and confirmed first, 99 at most ([Gmail help](https://support.google.com/mail/answer/22370?hl=en)).

### A domain of its own, or a subdomain of `mentorsassociation.org`

- **Mail reputation.** A domain of its own keeps complaints and bounces from training sends off the real domain. A subdomain such as `training.mentorsassociation.org` only partly does: mailbox providers do not publish how much they share between a subdomain and its parent ([Suped](https://www.suped.com/learn/email-deliverability/how-much-does-subdomain-reputation-affect-core-domain-reputation), a vendor). The subdomain also falls under the parent's DMARC policy (the published rule for mail that fails its sender check) unless it has its own.
- **Cost.** The subdomain is free to register. Its inbox costs the same.
- **Google Workspace.** Either can be a secondary domain there. A user on it is billed, except under Google Workspace for Nonprofits ([Google](https://knowledge.workspace.google.com/admin/domains/add-a-user-alias-domain-or-secondary-domain)); Business Starter is $8.40 a month or $84 a year ([Google](https://support.google.com/a/answer/15400543), as reported by a search; page not opened). The catch-all is a routing setting under Apps, Google Workspace, Gmail, Routing: *Change envelope recipient*, applied to *All inactive and unrecognized accounts* ([Google](https://knowledge.workspace.google.com/admin/gmail/advanced/get-misaddressed-email-in-a-catch-all-mailbox?hl=en)). That page names no edition, and whether the rule can be held to one domain is **not confirmed**. If it cannot, mail to any mistyped address on `mentorsassociation.org` would land in an inbox trainees can read. It also puts a shared password inside the Association's own Google Workspace.
- **The applications' member rule.** A person counts as a member when their address ends with exactly `@` and the chapter's mail domain (`feedback/sending.py`, line 112; `ambassador/lookup.py`, `is_member_address`), and mail counts as internal on an exact domain match (`comms/service.py`, `_is_internal_address`). So neither a new domain nor a subdomain makes the ten people members. **It would** if either were ever added to *Mentor email domain* or *Internal domains*; the limit refuses that at Save.

A domain of its own wins on the first and third points for about $11 a year.

### A0. First, a check for the tester (no change)

Signed in as an administrator, System Settings, **Feature readiness**, **Mailing list sync**: write down the words after "connected as", the last push and its counts. The Integrations tab, Constant Contact, shows the account and the members of the standing list. **Nobody signs off an email campaign, ticks *Keep a copy in Constant Contact*, or presses *Sync now* until this is read.** Then decision 6.

### What Doug does

The coordinator puts these steps on a runbook page before Doug runs them, since they are more than three. Step labels marked **(label not confirmed)** come from the vendor's help page or from knowledge, not from the screen.

**Before you start:** a browser; the Association's Cloudflare sign-in; a payment card; a mobile telephone; your password manager. No terminal is used. Two values are only yours to supply, because no file I may read holds them: the Association's postal address and its telephone number.

#### Section 1. Register the domain, at Cloudflare

**Step 1.** Open the Cloudflare dashboard and sign in to the Association's account.

- **Where:** a browser, the address bar

```
https://dash.cloudflare.com/
```

- **You should see:** the account that lists `mentorsassociation.org` and `businessmentorsassociation.org`.
- **If not:** stop; you are in another Cloudflare account.
- **What it does:** opens the account that already runs the Association's names.

**Step 2.** Type the domain below in the search box and click **Search**.

- **Where:** Cloudflare dashboard, left menu, **Domain Registration**, **Register Domains**

```
bma-training.org
```

- **You should see:** `bma-training.org` with a **Purchase** button and a yearly price near $8.50 to $11.20.
- **If not:** if it is taken or the price is much higher, stop and tell me exactly what you see.
- **What it does:** checks the name is still free.

**Step 3.** Click **Purchase**.

- **Where:** the same page, the row for the domain
- **You should see:** a page with **Payment option**, contact details and **Payment**.
- **If not:** stop and tell me exactly what you see.
- **What it does:** starts the purchase.

**Step 4.** Choose **1 year**.

- **Where:** the purchase page, **Payment option**
- **You should see:** one year's price.
- **If not:** stop and tell me exactly what you see.
- **What it does:** keeps the first cost small; it renews by itself.

**Step 5.** Fill in the Association's own contact: first name `Doug`, last name `Bower`, organization and email below, then the Association's postal address and telephone.

- **Where:** the purchase page, the contact details

```
Business Mentors Association
```

- **You should see:** the form complete. Email: `admin@mentorsassociation.org`.
- **If not:** stop and tell me exactly what you see.
- **What it does:** names the Association as owner. The registry may email that address.

**Step 6.** Click **Complete purchase**.

- **Where:** the purchase page, the foot
- **Warning:** This spends money and cannot be undone for this year. To let it end, turn **Auto-renew** off.
- **You should see:** `bma-training.org` listed as registered, with **Auto-renew** on.
- **If not:** stop and tell me exactly what you see.
- **What it does:** buys the domain.

**Report back:** the date the domain renews, from step 6. Steps follow [Cloudflare's own list](https://developers.cloudflare.com/registrar/get-started/register-domain/).

#### Section 2. Make the inbox, at Fastmail

**Step 7.** Open Fastmail's sign-up.

- **Where:** a browser, the address bar

```
https://www.fastmail.com/pricing/
```

- **You should see:** the plans, with **Individual**.
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the inbox service.

**Step 8.** Start the sign-up with the account address below.

- **Where:** the Individual plan

```
bmatraining@fastmail.com
```

- **You should see:** the address accepted. A telephone number may be asked for, for one text code.
- **If not:** if the address is taken, use `bma.training.inbox@fastmail.com` and tell me.
- **What it does:** makes the account. This is the training inbox's user name.

**Step 9.** Let your password manager make the password: 16 letters and digits, with no semicolon and no vertical bar.

- **Where:** the sign-up form, the password box
- **You should see:** the password saved in the password manager.
- **If not:** stop and tell me exactly what you see.
- **What it does:** the setting *Training sign-ins* cannot hold those two characters. Never send me the password.

**Step 10.** Choose **Individual**, yearly, and pay.

- **Where:** Fastmail, **Settings**, **Billing** (label not confirmed)
- **Warning:** This spends $60.
- **You should see:** the account active, $60 for 12 months.
- **If not:** stop and tell me exactly what you see.
- **What it does:** ends the trial. A trial sends 120 messages a day at most.

**Step 11.** Type the domain below and continue.

- **Where:** Fastmail, **Settings**, **Domains**, **Add or buy domain**, **Use a domain you already own**

```
bma-training.org
```

- **You should see:** a list of records to add, with red marks beside them.
- **If not:** stop and tell me exactly what you see.
- **What it does:** tells Fastmail to take this domain's mail.

**Report back:** nothing yet; go on to section 3 with the Fastmail tab open.

#### Section 3. Point the domain at the inbox, at Cloudflare

Every step here is in the Cloudflare dashboard, `bma-training.org`, **DNS**, **Records**, **Add record**. The values are from [Fastmail's own page](https://www.fastmail.com/help/articles/1500000280261). If the Fastmail tab shows a different value, stop and tell me. Any record can be undone by deleting it on the same page.

**Step 12.** Add one record, then click **Save**.

- **Where:** Cloudflare dashboard, `bma-training.org`, **DNS**, **Records**, **Add record**
- **Type:** `MX`
- **Name:**

```
@
```

- **Mail server:**

```
in1-smtp.messagingengine.com
```

- **Priority: 10**
- **You should see:** the record in the list.
- **If not:** stop and tell me exactly what you see.
- **What it does:** sends the domain's mail to Fastmail.

**Step 13.** Add one record, then click **Save**.

- **Where:** Cloudflare dashboard, `bma-training.org`, **DNS**, **Records**, **Add record**
- **Type:** `MX`
- **Name:**

```
@
```

- **Mail server:**

```
in2-smtp.messagingengine.com
```

- **Priority: 20**
- **You should see:** the record in the list.
- **If not:** stop and tell me exactly what you see.
- **What it does:** the second mail server, if the first is down.

**Step 14.** Add one record, then click **Save**.

- **Where:** Cloudflare dashboard, `bma-training.org`, **DNS**, **Records**, **Add record**
- **Type:** `TXT`
- **Name:**

```
@
```

- **Content:**

```
v=spf1 include:spf.messagingengine.com ?all
```

- **You should see:** the record in the list.
- **If not:** stop and tell me exactly what you see.
- **What it does:** says Fastmail may send for the domain.

**Step 15.** Add one record, then click **Save**.

- **Where:** Cloudflare dashboard, `bma-training.org`, **DNS**, **Records**, **Add record**
- **Type:** `CNAME`
- **Name:**

```
fm1._domainkey
```

- **Target:**

```
fm1.bma-training.org.dkim.fmhosted.com
```

- **Proxy status: DNS only (grey cloud)**
- **You should see:** the record in the list.
- **If not:** stop and tell me exactly what you see.
- **What it does:** lets a receiver check a message really came from the domain.

**Step 16.** Add one record, then click **Save**.

- **Where:** Cloudflare dashboard, `bma-training.org`, **DNS**, **Records**, **Add record**
- **Type:** `CNAME`
- **Name:**

```
fm2._domainkey
```

- **Target:**

```
fm2.bma-training.org.dkim.fmhosted.com
```

- **Proxy status: DNS only (grey cloud)**
- **You should see:** the record in the list.
- **If not:** stop and tell me exactly what you see.
- **What it does:** lets a receiver check a message really came from the domain.

**Step 17.** Add one record, then click **Save**.

- **Where:** Cloudflare dashboard, `bma-training.org`, **DNS**, **Records**, **Add record**
- **Type:** `CNAME`
- **Name:**

```
fm3._domainkey
```

- **Target:**

```
fm3.bma-training.org.dkim.fmhosted.com
```

- **Proxy status: DNS only (grey cloud)**
- **You should see:** the record in the list.
- **If not:** stop and tell me exactly what you see.
- **What it does:** lets a receiver check a message really came from the domain.

**Step 18.** Add one record, then click **Save**.

- **Where:** Cloudflare dashboard, `bma-training.org`, **DNS**, **Records**, **Add record**
- **Type:** `TXT`
- **Name:**

```
_dmarc
```

- **Content:**

```
v=DMARC1; p=none;
```

- **You should see:** the record in the list.
- **If not:** stop and tell me exactly what you see.
- **What it does:** publishes the domain's policy, asking receivers to refuse nothing.

#### Section 4. Make the inbox take every address, at Fastmail

**Step 19.** Click **Recheck DNS**.

- **Where:** Fastmail, **Settings**, **Domains**, `bma-training.org`
- **You should see:** green marks beside every record. It can take from minutes to a day.
- **If not:** wait an hour and click again; after a day, stop and tell me exactly what you see.
- **What it does:** confirms section 3.

**Step 20.** Type the one character below, and choose `bma-training.org` from the list beside it.

- **Where:** Fastmail, **Settings**, **My email addresses**, **Add address**, **Create an alias**

```
*
```

- **You should see:** `*@bma-training.org` with its delivery options.
- **If not:** stop and tell me exactly what you see.
- **What it does:** makes every address on the domain land here.

**Step 21.** Click **Save**.

- **Where:** the same screen
- **You should see:** `*@bma-training.org` in the list of addresses.
- **If not:** stop and tell me exactly what you see.
- **What it does:** switches the catch-all on.

**Step 22.** Turn on **Auto-purge** and set the number of days below, then save.

- **Where:** Fastmail, **Settings**, **Folders**, **Inbox**, **Show advanced preferences**
- **Warning:** From then on, a message older than 7 days is deleted for good and cannot be brought back.

```
7
```

- **You should see:** the Inbox set to delete after 7 days.
- **If not:** stop and tell me exactly what you see.
- **What it does:** empties the training inbox by itself (section C). Pinned messages stay.

**Step 23.** Send a message to the address below, with the subject `Catch-all test`.

- **Where:** your own ordinary mailbox, a new message

```
nobody.at.all@bma-training.org
```

- **You should see:** the message in the Fastmail inbox within a few minutes.
- **If not:** stop and tell me exactly what you see.
- **What it does:** proves the catch-all.

**Step 24.** Read the From line; if it is not `nobody.at.all@bma-training.org`, click it and type that address. Send.

- **Where:** Fastmail, that message, **Reply**

```
nobody.at.all@bma-training.org
```

- **You should see:** the reply in your own mailbox, from `nobody.at.all@bma-training.org`.
- **If not:** stop and tell me exactly what you see.
- **What it does:** proves a trainee can write as an invented person. Whether the From line is right by itself is **not confirmed** by Fastmail's page.

**Step 25.** Sign in with the user name below and the password from your password manager.

- **Where:** a private browser window, https://www.fastmail.com/login/

```
bmatraining@fastmail.com
```

- **You should see:** the inbox, with no second code asked for.
- **If not:** if a code is asked for, stop and tell me exactly what you see.
- **What it does:** proves a trainee on a new computer can get in. I could **not confirm** in Fastmail's help that none is ever asked.

**Report back:** what the From line read in the Reply step, and whether the last step asked for a code. Never the password.

#### Section 5. Make the training Constant Contact account

Do this section only after decision 3. It is needed in either case, so that sign-off has an account to copy the list to.

**Step 26.** Open Constant Contact's developer address.

- **Where:** a **private** browser window, the address bar

```
https://app.constantcontact.com/pages/dma/portal
```

- **You should see:** a sign-in page with **Sign up**.
- **If not:** if **My Applications** opens, that browser is signed in to an account; close it and use a new private window.
- **What it does:** a private window keeps the Association's real account out of this.

**Step 27.** Click **Sign up**.

- **Where:** the sign-in page
- **You should see:** a form asking for at least an email address and a password.
- **If not:** if it asks for a card, stop and tell me exactly what you see.
- **What it does:** starts a trial account.

**Step 28.** Type the email below. The organization name is `BMA Training`. Your password manager makes the password, again with no semicolon and no vertical bar. First name `Mark`, last name `Marketing`; the Association's telephone.

- **Where:** the sign-up form

```
mark.marketing@bma-training.org
```

- **You should see:** the form complete.
- **If not:** stop and tell me exactly what you see.
- **What it does:** the address on the training mail domain is how the software will know this account is the training one.

**Step 29.** Click the button that completes it: **Get Started**, **Sign up** or **Create account**.

- **Where:** the sign-up form
- **You should see:** a message that a confirmation email was sent, or the home screen.
- **If not:** stop and tell me exactly what you see.
- **What it does:** makes the account.

**Step 30.** Click its confirmation link.

- **Where:** the Fastmail inbox, the message from Constant Contact
- **You should see:** the address confirmed.
- **If not:** wait 20 minutes and look in Spam; then stop and tell me exactly what you see.
- **What it does:** Constant Contact sends nothing until the account's address is verified.

**Step 31.** Choose text message and give your own mobile number.

- **Where:** Constant Contact, the second-factor screen
- **You should see:** a code by text, then the home screen.
- **If not:** stop and tell me exactly what you see.
- **What it does:** Constant Contact requires this of every user and it cannot be turned off.

**Step 32.** Type the Association's postal address and save.

- **Where:** Constant Contact, the account's settings, the organization's address (label not confirmed)
- **You should see:** the address saved.
- **If not:** stop and tell me exactly what you see.
- **What it does:** United States law requires a postal address at the foot of each email.

**Report back:** that the account exists. Never its password.

**What it costs.** The trial lasts 30 days and sends to 100 people in all ([Constant Contact](https://knowledgebase.constantcontact.com/articles/KnowledgeBase/5549-constant-contact-free-trial?lang=en_US)). A trainee uses 9 or 10 in each of two courses, so the trial serves about five trainees. After it the Lite plan is $12 a month for up to 500 contacts, one user: from third-party pages, because Constant Contact's own price page refused to be read. That is $144 a year. **The upgrade is not a step here;** it follows decision 3.

#### Section 6. Register the application, at Constant Contact

**Step 33.** Open the developer address again.

- **Where:** the same private window, the address bar

```
https://app.constantcontact.com/pages/dma/portal
```

- **You should see:** **My Applications**, empty, with **New Application**.
- **If not:** if *Business Mentors Association applications* is listed, stop: this is the real account.
- **What it does:** each account needs an application of its own.

**Step 34.** Click **New Application**.

- **Where:** **My Applications**
- **You should see:** a box asking for a name.
- **If not:** stop and tell me exactly what you see.
- **What it does:** starts it.

**Step 35.** Type the name below.

- **Where:** the New Application box, the name

```
BMA Training applications
```

- **You should see:** the name in the box.
- **If not:** stop and tell me exactly what you see.
- **What it does:** is shown on the permission screen, so a wrong account is noticed.

**Step 36.** Choose **Authorization Code Flow and Implicit Flow**.

- **Where:** the same box
- **You should see:** it selected.
- **If not:** stop and tell me exactly what you see.
- **What it does:** the kind of permission our software uses.

**Step 37.** Choose **Rotating Refresh Tokens**.

- **Where:** the same box
- **You should see:** it selected.
- **If not:** stop and tell me exactly what you see.
- **What it does:** the software keeps renewing its own permission.

**Step 38.** Click **Create**.

- **Where:** the same box
- **You should see:** the application listed.
- **If not:** stop and tell me exactly what you see.
- **What it does:** makes the application.

**Step 39.** Click **edit**.

- **Where:** **My Applications**, `BMA Training applications`
- **You should see:** its details, with an **API Key**.
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the values the software needs.

**Step 40.** Replace what is there with the address below.

- **Where:** the details, the box **Redirect URI**

```
https://apps.businessmentorsassociation.org/api/setup/mailing/callback
```

- **You should see:** exactly that address.
- **If not:** stop and tell me exactly what you see.
- **What it does:** the one place Constant Contact may send the permission to.

**Step 41.** Click **Generate Client Secret** and copy the secret into your password manager, with the API Key.

- **Where:** the details
- **You should see:** a long value, shown once.
- **If not:** generate another; the first stops working.
- **What it does:** the application's own password.

**Step 42.** Click **Save**.

- **Where:** the details
- **You should see:** no message about unsaved changes.
- **If not:** stop and tell me exactly what you see.
- **What it does:** keeps the redirect address.

**Report back:** that the API Key and the secret are in your password manager. Never send me the secret.

#### Section 7. Connect it, after the limit of section B is released

The order matters. Saving the new API Key does **not** end the old connection: the stored permission keeps working for up to a day.

**Step 43.** Set it to **Off**, with the reason below, and save.

- **Where:** https://apps.businessmentorsassociation.org/setup/, signed in as a CRM administrator, the setting **Mailing list sync**
- **Warning:** This stops the Association's own mailing copy as well.

```
Moving to the training Constant Contact account (156)
```

- **You should see:** Off.
- **If not:** stop and tell me exactly what you see.
- **What it does:** stops the nightly copy and the hourly read. Undo: set it to On.

**Step 44.** Click **Disconnect**.

- **Where:** https://apps.businessmentorsassociation.org/setup/, signed in as a CRM administrator, **Feature readiness**, **Mailing list sync**
- **Warning:** The present connection is deleted. To undo it, that account's API Key and secret must be saved again and **Connect** pressed as its owner.
- **You should see:** *Not connected.*
- **If not:** stop and tell me exactly what you see.
- **What it does:** ends the software's hold on the account it uses now.

**Step 45.** Read it. Change nothing.

- **Where:** https://apps.businessmentorsassociation.org/setup/, signed in as a CRM administrator, the setting **Sandbox address domain**
- **You should see:** `bma.test`.
- **If not:** stop and tell me exactly what you see.
- **What it does:** the limit works only beside it.

**Step 46.** Type the domain below and save, with the reason `156`.

- **Where:** https://apps.businessmentorsassociation.org/setup/, signed in as a CRM administrator, the new setting **Training mail domain**

```
bma-training.org
```

- **You should see:** `bma-training.org`.
- **If not:** stop and tell me exactly what you see.
- **What it does:** switches the limit on, before anything is connected.

**Step 47.** Paste the API Key of `BMA Training applications`, with the reason `156`, and save.

- **Where:** https://apps.businessmentorsassociation.org/setup/, signed in as a CRM administrator, the setting **Mailing service client ID**
- **You should see:** the new value.
- **If not:** stop and tell me exactly what you see.
- **What it does:** names the training application.

**Step 48.** Paste its secret, with the reason `156`, and save.

- **Where:** https://apps.businessmentorsassociation.org/setup/, signed in as a CRM administrator, the setting **Mailing service client secret**
- **You should see:** **set**.
- **If not:** stop and tell me exactly what you see.
- **What it does:** its password; it is never shown again.

**Step 49.** Click **Connect**.

- **Where:** https://apps.businessmentorsassociation.org/setup/, signed in as a CRM administrator, **Feature readiness**, **Mailing list sync**, in the browser where only the training account is signed in
- **You should see:** Constant Contact asking permission for **BMA Training applications**.
- **If not:** if it names any other application, close the page and stop.
- **What it does:** asks for the permission.

**Step 50.** Click **Allow**.

- **Where:** Constant Contact's permission screen
- **You should see:** back on Feature readiness, connected as `BMA Training`.
- **If not:** if it says the account is refused, that is the limit working; stop and tell me exactly what you see.
- **What it does:** connects the training account.

**Step 51.** Run its dry run. Do not press Apply.

- **Where:** https://apps.businessmentorsassociation.org/setup/, signed in as a CRM administrator, **Operations**, the mailing push
- **You should see:** every address ends `@bma-training.org`.
- **If not:** press nothing; stop and tell me exactly what you see.
- **What it does:** lists who would be copied, before anything is.

**Step 52.** Set it to **On**, with the reason `156`, and save.

- **Where:** https://apps.businessmentorsassociation.org/setup/, signed in as a CRM administrator, the setting **Mailing list sync**
- **You should see:** On.
- **If not:** stop and tell me exactly what you see.
- **What it does:** starts the nightly copy to the training account.

**Report back:** the account name after *connected as*, and the dry run's text.

**Not confirmed, all of section A:** Cloudflare's and Fastmail's button labels where marked; whether Fastmail ever asks a new browser for a code; whether Fastmail's terms allow a sign-in shared by trainees on the Individual plan; Constant Contact's own prices; whether its interface for software keeps working when a trial ends.

## B. The limit

**In one sentence:** a new setting, *Training mail domain*, makes Constant Contact accept only that domain's addresses and only an account that belongs to that domain, while `bma.test` stays refused everywhere.

**Doug asked for an exception that lets the applications send to, list and copy that domain. That part needs no code** (see "What Doug should know first", 2). Email from the shared mailbox, confirmations and reminders already reach `bma-training.org`, and do not reach `bma.test`. The build is the limit that makes this safe.

**The one place:** `core/sandbox_addresses.py`, beside the present rule. `is_sandbox_address` does not change. Two functions are added: `training_mail_domain(settings)`, and `may_enter_mailing(address, settings)`, which is true only for an address on exactly that domain, not a subdomain, when the setting is filled.

**The setting:** `TRAINING_MAIL_DOMAIN`, *Training mail domain*, System Settings, Platform, Training sandbox. Read per request. **Default empty: today's behaviour on every system, unchanged.** Save refuses, in words, a value that: is not a domain; is, contains or sits under the sandbox domain; is *Mentor email domain* or one of *Internal domains*; is a free mail domain such as `gmail.com`; or is given while *Sandbox address domain* is blank.

**A system with no sandbox domain** (every chapter): the setting cannot be saved there, and empty does nothing. If the sandbox domain is cleared later while the training mail domain is still filled, Constant Contact is refused altogether, and nothing else changes. It fails closed.

### How the real account is kept out, by the software

**The rule:** while *Training mail domain* is filled, the connected account's own contact email must be on that domain. The training account is made as `mark.marketing@bma-training.org`; the real one is `admin@mentorsassociation.org`, so it can never pass. The organization's name is not used: anyone can type any name.

**The check sits in `MailingClient._request`** (`core/mailing.py`), so no caller can go round it. Before its first call of any kind, reading included, a client reads the account summary and compares `contact_email`. No match, no answer, or no such field: every call is refused, "This system may use only its training Constant Contact account". That the vendor returns `contact_email` is written in our code as inferred (`core/mailing.py`, account notes and line 687); **one live read must prove it before release**. If it is absent, the check falls back to a stored account identifier.

**Connect** is checked too. Today the callback writes a custom field into the account **before** the connection is saved (`setup/mailing.py`, line 155). The check goes before that line; a wrong account is refused and nothing is stored or written.

**The addresses** are checked twice. The plan leaves out every address that may not enter, so the dry run tells the truth (`core/mailing_sync.py`, line 314). `MailingClient.import_contacts` refuses the whole call if one such address is in it.

**The check that must pass before sync is switched on:** Feature readiness, *Mailing list sync*, gains the line "account: BMA Training, on bma-training.org". The switches *Mailing list sync*, *Campaign list copies* and *Campaign send report* do nothing until it passes, because every call is refused.

### Every caller

- **Constant Contact, the standing list** (`core/mailing_sync.run_push`): limited. Today it copies every contact who ticked marketing email, a real person included.
- **Constant Contact, a list's copy**, the nightly pass, *Sync now* and sign-off (`campaigns/list_sync.py`): limited.
- **Constant Contact, the older per-campaign push** (`campaigns/email.py`, line 416): limited. **It has no sandbox check today**: with *Campaign list copies* off and *Campaign emails* on, it would copy `bma.test` addresses. The second address check closes that.
- **The hourly read of unsubscribes, the send report, *Pick the email*, the integration check:** the account check covers them.
- **Email sent through Google** (`core/gmail.py`, line 291), and through it Submission Admin, quick email, event confirmations and reminders, surveys, news, passwords: unchanged. The training mail domain is reached; `bma.test` is refused.
- **Google Drive sharing and the members' Google group** (`core/gdrive.py`, line 650; `core/google_directory.py`, line 293): they would accept the training mail domain today. Doug asked for sending, listing and copying only, so the new domain is **added** to what these two refuse.
- **Training mentors** (`TRAINING_MENTORS`), courses, the integrity check, calendar events: unchanged; they look at `bma.test` only. A person with a chapter sign-in must never be given an address on the training mail domain, because their password email would land in the shared inbox.
- **Public forms:** unchanged. They accept `bma-training.org` and refuse `bma.test` (run on the information request form; the event registration form uses the same check).

### The tests

1. Setting empty: every existing test of `tests/test_sandbox_addresses.py`, `test_mailing_sync.py`, `test_list_sync.py` and `test_campaign_send_report.py` passes unchanged.
2. Filled: `bma.test` still refused by Gmail, Drive, the group and Constant Contact.
3. Filled: a plan of one training, one `bma.test` and one real address holds only the first, for the standing list, a list's copy and the older push; `import_contacts` with a real address raises and makes no call.
4. Look-alikes refused: `x@sub.bma-training.org`, `x@bma-training.org.example.com`, `x@notbma-training.org`.
5. Account on another domain, summary unreadable, or no contact email: no call but the summary is made, for reads and writes.
6. Connect with the wrong account: nothing written there, nothing stored here.
7. Each refused value at Save; sandbox domain cleared later: Constant Contact refused.
8. Every place that makes a `MailingClient` is listed, and a new one fails the test.

### The undo

In this order: *Mailing list sync* Off; **Disconnect**; then clear *Training mail domain*. Clearing it first would lift the limit while the training account is still connected, and the next push would copy real opted-in people into an account trainees can send from. So Save refuses to clear it while an account is connected.

### Every way it could still reach a real person

1. **A trainee types a real address into the applications.** Any reply, quick email or event registration goes out from the real `info@mentorsassociation.org`. This is so today. Decision 5 closes it for training sign-ins; the public forms stay open to anyone, as they must.
2. **A trainee types a real address into Constant Contact itself,** if trainees sign in there. Our software cannot see it. Decision 3 closes it.
3. **A trainee writes to a real address from the training inbox.** Our software cannot see it, and any signed-in member can read that password on a course page. What limits it: the domain is not the Association's, and Fastmail has its own sending limits. The same password lets someone change the inbox's settings; Doug's telephone and password manager are the way back.
4. **The domain lapses and someone else registers it.** The ten "invented" people would then be real mailboxes. Keep Auto-renew on; undo section B before ever letting it go.
5. **The setting is filled with the wrong domain.** Save refuses the obvious ones, not a stranger's domain typed by mistake. The dry run in section 7 is the check.
6. **A real person registers with an address on the training mail domain:** not possible for a stranger to receive; it lands in the training inbox.
7. **While connected to the training account, the Association has no real mailing copy.** There is one connection per system. Its newsletter sign-ups stay in the CRM and reach nobody.

## C. Clearing the account and the inbox

What grows: for each trainee and course, a list, a sent email and nine or ten messages. The ten contacts do not grow in number. Nothing breaks if it is left for months, with two exceptions. *Pick the email* opens only the 25 latest emails of the last 30 days (`core/mailing.py`, `EMAILS_EXAMINED`). And **an unsubscribe is for good**: if one trainee clicks it on, say, Nora's copy, Constant Contact withholds that address from every later trainee and the counts read 9 where the course says 10.

1. **By hand, both, once a month.** No cost, about 15 minutes; it will be forgotten.
2. **The inbox by itself, Constant Contact by hand once a month.** Fastmail deletes messages 7 days after they arrive ([auto-purge](https://www.fastmail.help/hc/en-us/articles/9662440846735-Auto-purge), 1 to 365 days). Constant Contact: about 10 minutes.
3. **The nightly reset clears both.** The vendor offers deleting [lists](https://developer.constantcontact.com/api_guide/delete_lists.html) and contacts to software. A day or two of building, and a job that deletes in a vendor's account, which is the wrong thing to own if the wrong account is ever connected.

**Recommendation: 2.** Its cost is the monthly 10 minutes. The Constant Contact half, for a runbook page: delete every list whose name holds *Practice list*; delete sent emails older than 30 days; open Contacts, Unsubscribed, and if any of the ten is there, tell the coordinator. The remedy is a new address for that person in the seeder (`nora2@` works at once, because the inbox takes every address), not a re-subscription. Course cost: a line telling trainees never to press Unsubscribe.

## D. The Gmail filter for topic 157

**A filter that archives would break the course.** The poller asks Gmail for `in:inbox newer_than:2d` (`ops/inbound.py`, lines 45 and 234). Archiving removes a message from the inbox ([Google](https://developers.google.com/workspace/gmail/api/guides/filter_settings)), so the poller would never see it. Riley's email would not arrive, and her reply would not reopen a closed request, because reopening looks only at threads that same query found (`_reopen_after_close`, line 160). *Other correspondence* reads `in:inbox` too (`ops/router.py`, line 789). Only an open request's own conversation, which is read by its thread, would still show it.

**What works today: label it, keep it in the inbox, and move it to another tab.** The filter below does that. A label does not change `in:inbox`, and the poller skips only drafts, spam and bin (`_capture_thread`); it never looks at read or unread. **Not confirmed:** that a message in the Forums tab still answers to `in:inbox`. I believe it does; Google's page does not say. The last step proves it.

**Before you start:** a browser signed in to Gmail as `info@mentorsassociation.org`, the shared mailbox itself.

**Step 1.** Under **Categories**, tick **Forums**, then click **Save Changes**.

- **Where:** Gmail, signed in as `info@mentorsassociation.org`, the gear at the top right, **See all settings**, the tab **Inbox**
- **You should see:** a **Forums** tab above the messages.
- **If not:** if there is no Categories list, set **Inbox type** to **Default** first.
- **What it does:** gives the training mail a tab away from Primary. Undo: untick it.

**Step 2.** Click **Create a new filter**.

- **Where:** Gmail, the gear, **See all settings**, the tab **Filters and Blocked Addresses**
- **You should see:** a small form.
- **If not:** stop and tell me exactly what you see.
- **What it does:** starts the filter.

**Step 3.** Type the line below.

- **Where:** the form, the box **Has the words**; leave every other box empty

```
from:(@bma-training.org) OR to:(@bma-training.org)
```

- **You should see:** the line in the box.
- **If not:** stop and tell me exactly what you see.
- **What it does:** names mail from or to the training mail domain, and nothing else.

**Step 4.** Click **Create filter**.

- **Where:** the form
- **You should see:** a list of tick boxes.
- **If not:** stop and tell me exactly what you see.
- **What it does:** moves to what the filter does.

**Step 5.** Type the name below and click **Create**.

- **Where:** the tick boxes, **Apply the label**, **Choose label**, **New label**

```
Training mail
```

- **You should see:** `Training mail` chosen and ticked.
- **If not:** stop and tell me exactly what you see.
- **What it does:** marks every such message.

**Step 6.** Tick **Mark as read**.

- **Where:** the tick boxes
- **You should see:** it ticked.
- **If not:** stop and tell me exactly what you see.
- **What it does:** no unread count for staff. The application does not look at it.

**Step 7.** Tick **Never send it to Spam**.

- **Where:** the tick boxes
- **You should see:** it ticked.
- **If not:** stop and tell me exactly what you see.
- **What it does:** the application ignores spam, so a message there would be lost.

**Step 8.** Choose **Forums**.

- **Where:** the tick boxes, **Categorize as**
- **You should see:** Forums chosen.
- **If not:** stop and tell me exactly what you see.
- **What it does:** moves it out of the Primary tab.

**Step 9.** Leave it **not** ticked.

- **Where:** the tick boxes, **Skip the Inbox (Archive it)**
- **You should see:** it empty.
- **If not:** untick it.
- **What it does:** ticking it hides the message from the application.

**Step 10.** Click **Create filter**.

- **Where:** the form
- **You should see:** the filter listed. To undo: **delete** beside it.
- **If not:** stop and tell me exactly what you see.
- **What it does:** switches it on.

**Step 11.** Send a message to the address below, subject `Filter test`, text `Test`.

- **Where:** the training inbox, a new message from `filter.test@bma-training.org`

```
info@mentorsassociation.org
```

- **You should see:** in the shared mailbox: under **Forums**, labelled *Training mail*, not under Primary. Within about 5 minutes, in Submission Admin: the row **Held-Email**.
- **If not:** if Submission Admin shows nothing after 15 minutes, delete the filter and tell me.
- **What it does:** proves the application still reads it. Then discard the row.

**Report back:** whether the row appeared, and which tab the message was under.

**To archive as Doug asked needs a code change:** the poller and *Other correspondence* would also read the label, for example `{in:inbox label:training-mail} newer_than:2d`. The label's name becomes a setting, empty by default. Small, with tests. Only after it is released is **Skip the Inbox** ticked (decision 8).

**A finding of its own.** The reset empties the applications' record of emails at 10:00 UTC, while the poller looks back two days (`ops_inbound_window_days`, `core/config.py`, line 417). So every email of the last two days still in the inbox is likely captured again each morning as new, training and real alike. The course says the queue "holds only today's arrivals"; it does not. Inferred from the code, not seen.

## E. Answers from the code

"Live" marks what only the running system can show.

### 156 point 7

1. **The ladder.** Unqualified; then three levels inside Qualified: **Identified, Contactable, Referred**; and Disqualified. Converted is a status, not a level (`campaigns/ladder.py`, module notes). **An email-only lead is Identified, not Contactable.** Contactable needs a named person **and** a phone or an email; a referrer with either makes it Referred (`placed`, line 106). So the course's email-only tailor **is** listed in *Find contacts*.
2. **Email domain in a campaign list: not in the list offered by default** (`campaigns/audience.py`, line 133). The email field can be added in the setting *Campaign list fields*, with "contains" and the domain; there is no "ends with" (line 194). With *Campaign list query* on, fields come from the CRM itself, but the 12-22-26 sitting found the screen still offers the short list. **Doug's fallback cannot be done as written:** *Lead Source* belongs to a lead, not to a contact. The contact field that is offered is *How did you hear*. Live: whether *Campaign list fields* is already filled.
3. **Promote this event, email: "Opted-in prospects (Engaged and later)"** (`campaigns/router.py`, line 2447; `campaigns/ready_made.py`, line 67). It takes contacts typed Prospect, at Engaged or Opportunity, who ticked marketing email, and who are not already a client, partner, funder or mentor. **It is not held to the ten.** Any real person who fits is on it, and today would be copied to Constant Contact. Only the limit of section B makes it the ten. On the campaign's own screen the count may still include `bma.test` people who opted in, whom the copy leaves out. Live: who is on it now.
4. **The import's memory is emptied every night: yes.** `prospect_import_row`, `prospect_import_batch` and `import_template` are emptied at 10:00 UTC (`core/sandbox_reset.py`, lines 108 to 124), and the demo template is put back. Campaign lists are emptied too.
5. **Hiring Your First Employee: no.** `training/demo-records.md` line 63 says it is dated the day before the capture and stays past under the date shift. The shift moves whole weeks, so it never catches up. Registration closes at the start time unless a closing time is set (`events/service.py`, line 497). `add_events` skips an event that exists, so rerunning the seeder does not help.

### 156 point 3

- **Where a course can offer a file: nowhere yet.** A course serves only PNG and JPEG pictures (`courses/router.py`, line 463). A file placed at `frontend/shared/training/leads-starter.csv` is served, with no program change, at `https://apps.businessmentorsassociation.org/shared/training/leads-starter.csv`. It goes out with a release and is public, which is harmless for invented rows.
- **The template: "State filing — Ohio Secretary of State"** (`campaigns/sandbox_demo.py`, line 85). It is the only one on the training system.
- **The headings do not match.** The course's file scores 0 of 10 against it, so nothing would be suggested. Run here with the import's own code.
- **Brightline Bakehouse's postal code: 44113** (`scripts/sandbox/deepen_showcase_records.py`, line 286; the 12-22-26 sitting read 44113 on its Details).
- **A second fault.** The import knows a row by its reference number, or else by name and postal code; the street is not used (`campaigns/imports.py`, line 151). So every trainee's Brightline row is the **same** row, and the second trainee of the day would see "an earlier import already created this row".

**The file that works, with no code change.** It uses the template's own headings, and a reference number that carries XX:

```
Entity Name,Charter Number,Principal Office Street,Principal Office City,Principal Office State,Principal Office ZIP,Agent Name,Agent Phone,Agent Email,Web Site,Filing Type
XX Practice Bakery,XX-0001,101 XX Street,Cleveland,OH,44113,,,,https://xxbakery.example,
XX Practice Plumbing,XX-0002,102 XX Street,Cleveland,OH,44114,,,,https://xxplumbing.example,
XX Practice Tailors,XX-0003,103 XX Street,Cleveland,OH,44115,,,xx.tailors@bma.test,,
XX Practice Florist,XX-0004,104 XX Street,Cleveland,OH,44102,,,,,
Brightline Bakehouse,XX-0005,105 XX Street,Cleveland,OH,44113,,,,,
```

Run through the import's own functions: recognised with a score of 1.0 and no differences; three rows enter Qualified at Identified, two Unqualified, as the course says; two trainees' rows never collide. Not run: the match to Brightline, which needs the CRM.

### 156 point 5

Names in quotation marks are what System Settings shows. The 12-16-26 read lists every one but *Personal outreach to leads* among the settings stored on the Association (names only, not values), so all states are **live** reads.

- **Marketing Management** (`campaigns_enabled`): contacts nobody.
- **Lead ladder**, "Lead qualification ladder" (`lead_ladder`): nobody.
- **Import templates** (`import_templates`): nobody.
- **Lead outreach**, "Personal outreach to leads" (`lead_outreach`): sends real email from the signed-in person's own chapter mailbox. A training person has none, so it is refused.
- **Campaign lists** (`campaign_lists`) and **Campaign list screens** (`campaign_list_screens`): nobody.
- **Campaign list sync**, "Campaign list copies" (`campaign_list_sync`): writes lists, people and a custom field to the connected Constant Contact account.
- **Campaign send report** (`campaign_send_report`): reads from that account, daily.
- **Email campaigns**, "Campaign emails" (`campaigns_email`): nobody by itself; with copies **off** it pushes people to Constant Contact.
- **Lead prefill**, "Fill in forms from campaign links" (`lead_prefill`): nobody.
- **Promote this event** (`event_promote`): nobody; it makes drafts.

**Three more are needed and are not in Doug's list:** "Campaigns send to lists only" (`campaign_lists_only`), which draws the *Audience and content* tab both courses use; "Campaign calls" (`campaigns_calls`), or promoting with **Call** ticked is refused; and "Mailing list sync" (`mailing_sync`) for the nightly pass, though sign-off copies without it.

### 156 point 6

Event Administration and Marketing Management both default to one team, **Marketing Admin Team** (`core/config.py`, lines 1011 and 1019), so one membership serves both. **Partner Management needs the Partner Management Team, and the script that makes the sign-ins gives Mark Marketing only Marketing Admin and Analytics Admin** (`scripts/sandbox/training_logins.py`, line 63). So step 2.5 of the events course very likely cannot be done as Mark. Live: his teams now.

### 157 point 3

1. **The info mailbox:** `info@mentorsassociation.org`; the 12-22-26 sitting shows it as the shared mailbox. Live: the setting *Shared mailbox*.
2. **The form's address:** `https://apps.businessmentorsassociation.org/info-request/` (`forms/info_request/__init__.py`, line 18). The course writes `information-request/`, which is wrong.
3. **Company: yes. Website: no** (`forms/info_request/schemas.py`, lines 16 to 26). **It never holds as Held-Company.** Naming Brightline Bakehouse links the request to the company on file, silently. Only the client intake, partner and funder forms hold (`forms/partner/orchestrator.py`, line 120; `forms/sponsor/orchestrator.py`, line 110). Step 6.3 must use one of those, as the draft already allows for.
4. **Held-Duplicate:** a second request from the same address on the same form within **24 hours** (`duplicate_hold_seconds`, 86,400, `core/config.py`, line 265). Discarded and held rows do not count as the first one. Live: whether the setting was changed.
5. **InfoRequestReply:** the application looks for that name (`core/config.py`, line 392) and opens a blank message, with no warning, if it is missing. Live only. *MentorAssignmentNotice* seemed to be missing on 12-22-26, so expect the same.

### What in the course drafts must change

- **Email course:** before sign-off, the list needs *Keep a copy in Constant Contact* ticked, the campaign must be **built**, and sign-off asks for the number of people to be typed. No step says so (`campaigns/email.py`, lines 286 and 298).
- **Events course:** the same, on the ready-made list, **every day**, since the reset empties the lists. All trainees share that one list and its copy. Step 4.1's `walkup.js@bma.test` is **refused** by the registration form; use `walkup.js@bma-training.org`.
- **Leads course:** its claim that the street keeps Brightline's row apart is wrong; the file above mends it.

## F. The seeder work of 156 point 2

**Where it belongs.** The event and its sponsor go in `scripts/sandbox/enrich_training_data.py`, in `EVENTS` and `EVENT_SHOWCASE`. Everything else goes in `scripts/sandbox/seed_outreach_data.py`, which runs after it, already runs as the CRM administrator (the applications' own key may not create a campaign), and already makes companies and contacts typed Prospect, campaigns and their recipients. `scripts/sandbox/targets.py` gains the training mail domain for the Association, so that these addresses are not rewritten to `bma.test`. All are idempotent by name and dry by default.

**What exists:** the partner Cuyahoga Small Business Alliance; the event, campaign and recipient vocabulary. **What does not:** any contact on a training mail domain, any contact with marketing email ticked (no script ticks it), Spring Pricing Workshop, its campaigns, registrations and engagement.

**What the request leaves out, and the courses need:**

- **Marketing email ticked and stage Engaged** on the ten. Without the tick the email count is 0; without the stage the ready-made list leaves them out.
- **No phone on the ten**, or the ready-made call list and the trainer's guide change their counts.
- **Recipients for both past campaigns**, or *Reached* reads 0.
- **Hiring Your First Employee moved ahead**, to 28 days after the capture. The weekly shift then keeps it 22 to 28 days ahead.

**A contradiction.** The attendee who becomes a client would stop being a Prospect, because the applications' own rule removes that type (`core/crm_upsert.merged_types`). The ten would be nine, and the email course's counts wrong. Decision 9.

**"Created about a week after the event" cannot be promised.** The report compares the engagement's **created** time with the event's (`events/reporting.py`, line 325), and the CRM sets that itself. Made on the clean night it reads about three weeks after, and the report credits it correctly all the same. The engagement's start date can say one week after.

Ten business names not found in `scripts/`, `training/`, `campaigns/` or `prds/`: Harbor Lane Candles, Birchwood Upholstery, Steelyard Fitness, Lorain Avenue Books, Old Brooklyn Soap, Shaker Square Tea, Flats Kayak, Edgewater Dog, Buckeye Clock, Larchmere Frames. An eleventh: Detroit Avenue Tile.

**What 152 also needs, for the same clean night:** the same `enrich_training_data.py` and `targets.py`; the correction of `OPEN-ITEMS.md` item 150 (8); one capture; one update of `training/association-training-guide.md` and `training/demo-records.md`. Both change counts the guide quotes: 152 Joe Mentor's clients, 156 the events (10 become 11) and the companies and contacts. The 12-22-26 sitting already found that guide out of date in twelve places. **The clean night must wait for the domain name,** which is inside ten records.

## G. Decisions for Doug

1. **Which domain?** (a) `bma-training.org`, about $11 a year, its own reputation. (b) `training.mentorsassociation.org`, free, tied to the real domain. **Recommended: (a).** Cost: one more thing to renew, and a short name shared with the British Medical Association.
2. **Where is the inbox?** (a) Fastmail, $60 a year, write as any address. (b) A user in the Association's Google Workspace, $0 to $84 a year, each trainee's address confirmed first, and a shared password inside the real Workspace. **Recommended: (a).** Cost: one more vendor, and any trainee could change its settings.
3. **Do trainees sign in to Constant Contact?** It asks every new browser for a code from a telephone. (a) No: that part of both courses becomes a guided look with pictures, and the trainee follows the link by hand, from the campaign's link and the person's code. Whether a contact's code is shown on screen must be checked. (b) Yes, with a trainer passing on codes: against "self-paced". (c) Yes, with a telephone number whose texts are forwarded to the training inbox: Constant Contact advises against shared sign-ins, and whether it accepts such a number is not confirmed. **Recommended: (a).** Cost: trainees do not send the email themselves, which Doug wanted on 12-20-26. It also closes one way to reach a real person, and may save the $144 a year.
4. **Approve the limit of section B?** (a) As designed. (b) No limit, relying on care: a real opted-in person can be copied into the training account. **Recommended: (a).** Cost: one build and release, and the training account must keep an address on the training mail domain.
5. **May training sign-ins email anyone outside the training mail domain?** (a) No: a person signed in with a `bma.test` user name may send only to the training mail domain. (b) As today. **Recommended: (a), as its own task.** Cost: testers signed in as training people can no longer send to Doug's own address, as on 12-22-26; they use the training inbox.
6. **The account connected today.** (a) After check A0, switch *Mailing list sync* off and disconnect now. (b) Leave it until the training account is ready. **Recommended: (a).** Cost: the Association has no mailing copy from now on; while this is the training system it cannot have both.
7. **Clearing.** (a) The inbox by itself after 7 days, Constant Contact by hand monthly. (b) All by hand. (c) Built into the reset. **Recommended: (a).** Cost: 10 minutes a month.
8. **The shared mailbox filter.** (a) Label and Forums tab, no archiving, now. (b) A small code change, then archive. **Recommended: (a), and (b) only if the tab still bothers staff.** Cost: the training mail stays in the inbox, under another tab.
9. **The attendee who became a client.** (a) An eleventh person, typed Client, on the training mail domain: three registrations from the ten and one from the eleventh. (b) One of the ten, left typed Prospect though a client. **Recommended: (a).** Cost: it differs from Doug's "four of the ten".
10. **The starter file.** (a) The template's own headings, and the file served from the shared folder: no code. (b) A second template and course downloads: two builds. **Recommended: (a).** Cost: trainees see headings such as "Principal Office Street".
11. **Partner Management in the events course.** (a) That one step signs in as Partner Manager. (b) Mark Marketing joins the Partner Management Team. **Recommended: (a).** Cost: one more sign-in for the trainee; (b) would change what Mark sees in every other course.

## Tasks for the coordinator

1. **Tester, now:** check A0 and the live reads of section E. Read only.
2. **Coordinator:** decision 6 to Doug with the result, before anything else.
3. **Coordinator:** after decisions 1 to 3, publish sections 1 to 6 as a runbook page, its labels checked on screen; section 7 after task 4.
4. **Helper:** the limit. `core/sandbox_addresses.py`, `core/mailing.py`, `core/mailing_sync.py`, `campaigns/email.py`, `setup/mailing.py`, `setup/readiness.py`, `core/gdrive.py`, `core/google_directory.py`, `core/config.py`, the settings registry, areas and fixture, and the tests of section B. First, one live read that the account summary returns `contact_email`.
5. **Helper, if decision 5 is (a):** the rule for training sign-ins, at the two sends in `comms/service.py`.
6. **Helper, if decision 8 is (b):** the label setting for the poller and *Other correspondence*.
7. **Helper:** `frontend/shared/training/leads-starter.csv`, with a test that runs it through the demo template.
8. **Helper, with 152:** the seeder work of section F, then one clean night with Doug's go, then the guide the same day.
9. **Doug or a course session:** the corrections to the four drafts in section E, and the filter of section D.
10. **Doug:** *Training sign-ins*. `scripts/add_training_signin.py` adds one role at a time and keeps the others; it asks for the password at the prompt, so a session never sees it. Roles: `Marketing`, `Submission Admin`, `Training inbox`, and `Training Constant Contact` only if decision 3 is not (a).
11. **Coordinator:** whether emails are captured again each morning (section D) deserves its own open item.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-22-26 13:07 | Claude (Claude Code, helper 156-training-mail-proposal) | First version: the proposals of 156 points 1 and 8, the Gmail filter of 157 point 2, the answers read in the code for 156 points 3, 5, 6 and 7 and 157 point 3, the seeder work, eleven decisions. Nothing built or changed. |
