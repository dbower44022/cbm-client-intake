# Plan · 155 — Enter one lead by hand in Marketing Management

Last Updated: 12-31-26 16:17 · Revision 0.2 — change log at the end.

Approved by Doug on 12-29-26, with its three recommendations and ruling 140; built, not yet released. The request is in `coordination/kickoff/155-new-lead-by-hand.md`, in Doug's words of 12-22-26.

Each fact is marked **verified** (read in the code or the document named, on 12-22-26, at main `b2cc9d10`) or **inferred**. No live system was opened.

## Decisions for Doug

### 1. How close must two business names be before the form asks?

A marketer types "Riverside Bakery". The chapter already holds the lead "RIVERSIDE BAKERY LLC" from a state filing.

- **A. The same name, ignoring capitals and extra spaces.** Simple, and it never asks without cause. It would miss the example above, and a state filing usually carries "LLC" or "Inc.", so it would miss many real repeats.
- **B. The same name, also ignoring punctuation and a company ending such as LLC, Inc., Corp. or Ltd.** It catches the example. It will sometimes ask about two different businesses. The cost of a wrong question is one press of **Add a second lead**.

**Recommended: B.** It only asks, so a wrong match costs one press, while a missed one costs a second lead for the same business. It costs a little more code and a few more reads of the CRM per save.

### 2. How does a chapter get the button?

The new Lead Source choice, "Entered by hand", must be added to each chapter's CRM, each with your go. Until then the CRM would refuse the lead.

- **A. The button appears when the chapter's CRM has the choice. No separate switch.** One step per chapter, and nobody sees a button that cannot work. Taking the button away later needs a release, because the choice cannot be removed once leads use it.
- **B. The button appears everywhere at once and, where the choice is missing, says why when pressed.** It follows the usual rule that a button explains itself. Cleveland's marketers would see a button that does nothing until their CRM is changed.
- **C. As A, plus a switch in System Settings.** The button can be turned off in a minute. It is one more setting to keep and one more step at each chapter.

**Recommended: A.** The Association's CRM gets the choice first, so you review there while no other chapter sees anything. The user interface standard (UI-8) already leaves out an action whose CRM field does not exist; this reads a missing choice the same way. The cost is the slower way back.

### 3. Which user guide?

You asked for the Marketing Management user guide to be updated. **There is none.** `DOCUMENTATION-INDEX.md` lists no such guide, and none is in the repository (verified).

- **A. Start one, `marketing-management.md`, holding only the Leads tab and this form.** The feature is documented on the day it ships. The guide says plainly that the other tabs are still to be written.
- **B. Write the whole guide now.** Complete, but it covers six tabs and is far larger than this feature.
- **C. No guide. The course and the release notes carry it.** Nothing extra to write. A marketer who has not taken the course has nowhere to look.

**Recommended: A.** Its cost is a guide that is visibly unfinished until someone writes the rest.

## Changed at Doug's look at the page, 12-31-26

These four answers replace the words further down where they differ.

1. **The new lead opens in the same tab,** as a lead now opens from the list (UI-30), not in one of its own. **Open that lead**, in the question about a repeated name, still opens a new tab.
2. **For a Duplicate, the message comes first,** and its **Close** opens the lead's page.
3. **A Duplicate's note says how it was found:** "(matched by website when entered by hand)". An import's note still ends "at import". With the Batch, this is the second difference between the two ways in.
4. **A postcard is promised only for a complete address.** The Leads list and the lead's page said one could go as soon as there was a street. They now ask for the street, city, state and ZIP code, as the postcard's own selection does. This changes the lead's page, which this plan had left as it was.

## Where the request and today's code differ

The request says saving applies "exactly the rules a one-row import applies". In these places it cannot be followed word for word. The plan's answer is given with each; say so if any is wrong.

1. **The import refuses a row without a full mailing address** (street, city, state and a United States ZIP code). You want only the business name required. The form therefore accepts any part of the address, or none, and still checks a ZIP code that is typed. The import itself keeps its rule. Verified: `campaigns/imports.py`, `_invalid_reason`.
2. **"Already known" is now called Duplicate.** Ruling 50 (10-19-26) replaced the word, and the leads carry **Stopped because: Duplicate**. The form writes and says Duplicate, as the import does. Verified: `config.EXIT_DUPLICATE`, `_lead_payload`.
3. **A known company is matched by name only when a postal code is typed.** A name alone matches nothing in the companies, so a lead entered with only a name is not marked Duplicate. The form says this under the ZIP code. Verified: `KnownIndex.match`.
4. **The level is set in the same write as the lead, not after it.** The import works the level out with the ladder's own rule and saves it with the lead. The result is the same as a later calculation, without a second write. The form uses that code. Verified: `_lead_payload` with `ladder_fields`.
5. **No new lead gets its code on the day it arrives.** An imported lead has none until a campaign first needs it, or someone presses **New code**. A lead entered by hand is treated the same way. Verified: `leadcode.ensure_for_lead` and its callers; the lead's page says "None yet — minted the first time a campaign needs it".
6. **The import never compares a row with the leads already held, other than rows it imported itself.** The question about a repeated name is therefore a new rule, used only by the form. It also works one way: a later state filing of the same business still makes its own lead, without asking. Verified: `KnownIndex` reads companies and contacts; `row_hash` includes the Lead Source.

## What the marketer sees

### The Leads tab

The toolbar's buttons become **+ New lead**, **Export** and **Refresh**, in that order. **+ New lead** is the page's main action, in gold, as **+ New campaign** is on the Campaigns tab.

The words for an empty list change from "No leads yet. They arrive from the public forms and from imports." to "No leads yet. They arrive from the public forms and from imports, or you can add one with + New lead." Where the button is absent, the old words stay.

### The form

A pop-up titled **New lead**. Labels sit above their boxes. The cursor starts in Business name.

**Business**

| Label | Box | Line under the box |
|---|---|---|
| Business name · Required | text, up to 255 characters | none |
| Website | text, up to 255 characters | "A website or an email makes the lead Qualified. With neither, it starts as Unqualified." |
| Street | text; a whole pasted address fills the four boxes, with **Undo** (UI-13) | none |
| City | text | none |
| State | a list of the two-letter codes | none |
| ZIP code | text | "With a ZIP code, the name is also checked against the companies we know." |

**Person**

| Label | Box | Line under the box |
|---|---|---|
| First name | text, up to 100 characters | none |
| Last name | text, up to 100 characters | none |
| Email | text, up to 255 characters | none |
| Phone | text, up to 50 characters; shown as (216) 555-0123 on leaving the box | none |

**Where it came from**

| Label | Box | Line under the box |
|---|---|---|
| Lead Source | a list: **Entered by hand** (already chosen), State filing, List, Partner file | none |

The other Lead Sources, such as Mentor request and Event registration, are not offered. The application writes those when the form itself arrives, and the reports count them as such.

Buttons at the foot: **Add lead** (gold), then **Cancel** at the right.

### Messages in the form

Under a box, in red, when the marketer leaves it and again on **Add lead**:

- Business name empty: "Enter the business name."
- Website: "Enter a web address like example.org."
- Email: "Enter an email address like name@example.com."
- ZIP code: "Enter a 5-digit ZIP code."

At the foot, on **Add lead**:

- One box needs attention: "One field needs attention." Several: "3 fields need attention." The first is scrolled into view.
- While saving, **Add lead** reads "Saving…". A second press says: "Still saving. The lead will open in a moment."
- **Cancel** with something typed: "Discard your changes?", with **Discard changes** and **Keep editing**.

### The question about a repeated name

It appears at the foot, in place of the buttons. Nothing typed is lost.

- One lead: "Riverside Bakery LLC, Lakewood 44107, is already a lead. It is Qualified, came from State filing and was added on 11/03/2026. Add a second lead with this name?"
- Several: "3 leads already have this name. The newest is Riverside Bakery LLC, Lakewood 44107. It is Qualified, came from State filing and was added on 11/03/2026. Add another lead with this name?"

A lead that is no longer worked says so: "It is stopped (Do Not Contact), came from …". A part the lead lacks, such as the city, is left out. The date follows the member's date format.

Buttons: **Open that lead** (opens it in its own tab; the form stays as it was), **Add a second lead**, and **Keep editing** at the right. With several, the second reads **Add another lead**.

### After saving

- **An ordinary save:** the pop-up closes, the Leads list reloads, and the new lead's page opens in its own tab, as every lead does today. If the browser blocks the new tab, the page opens in the same tab.
- **A Duplicate:** the lead is saved and its page opens in the same way. The Leads tab also shows a message pop-up, because this is news the marketer must have:
  - Title: "Added, and marked Duplicate"
  - Text, for a company: "Riverside Bakery matches the company Riverside Bakery LLC, which we already know, by website. The lead was saved, and no campaign will select it."
  - Text, for a contact: "Riverside Bakery matches the contact Ana Ruiz, whom we already know, by email. The lead was saved, and no campaign will select it."
  - Button: **Close**
- The match is named "by name and postal code", "by website" or "by email", the import's own three phrases.
- The lead's page needs no change. **Where it came from** shows Lead Source "Entered by hand", Batch "—", **Qualified by** the marketer's name when Qualified, and for a Duplicate the reason note and **Duplicate of company** (verified: `renderLead`). A match on a contact is named in the reason note only, as for an import.

### When it cannot save

Each message is shown at the foot, the form stays open, and nothing typed is lost.

| Case | Words |
|---|---|
| The CRM does not answer | "The CRM did not answer, so we cannot tell whether the lead was saved. Press Add lead again. If it was saved, you will be told it is already there." |
| The CRM refuses for lack of permission | the application's existing sentence, which names the missing permission |
| The CRM refuses a value | the application's existing sentence, which names the field |
| The same save is still running, from another press or tab | "This lead is still being saved. Wait a few seconds, then press Add lead again." |
| The choice was removed from the CRM after the page opened | "The lead was not saved. The CRM has no Lead Source called Entered by hand. Ask a CRM administrator to add it." |
| No application database | "The lead was not saved. This system has no application database, which adding a lead needs." |

## Who may use it

The Marketing Admin Team and CRM administrators: the same check as the rest of the Leads tab (`_require_user`). A caller from another team, who sees only the Calls tab, has neither the button nor the endpoint. Verified in `campaigns/router.py`.

The lead is written as the signed-in person. The Marketing Admin Role may already create leads (verified in `scripts/migrate_outreach_roles.py`; that every chapter's CRM matches is inferred). No permission changes.

A new lead is assigned to nobody, as an imported one is.

## How it runs through the import's code

Today the decision about one row sits inside the loop of `_plan_entries`, and the write of one row sits inside the loop of `apply_import` (verified). Calling those two whole would not do. They need an import batch, which would then appear in the Imports history for every lead, and they turn a CRM refusal into a count of errors, so the form could not say why.

The two pieces are moved out of the loops, unchanged, and both the import and the form call them. That leaves one copy.

| Function in `campaigns/imports.py` | Change |
|---|---|
| `normalise` | None. The form uses it: spaces tidied, state in capitals, email in lower case. |
| `_invalid_reason(row, *, address_required=True)` | New option. The import leaves it on. The form turns it off: the business name is required, and a ZIP code is checked when typed. |
| `KnownIndex.build` and `KnownIndex.match` | None. The form passes one row. |
| **`decide_row(row, match, settings, *, templated, ladder)`** | Moved out of `_plan_entries`: Duplicate, or new; Qualified or Unqualified through `entry_status_for`; the level through `entry_level`. The loop keeps the counting, the repeated-row checks and the lookup. |
| `_lead_payload` | One small change: with no batch name, the Batch field is left empty. An import always has a batch name, so its leads do not change. |
| **`create_lead(user_client, row, plan, batch_name, entry, *, ladder_fields)`** | Moved out of `apply_import`: builds the lead and creates it as the signed-in person. |
| **`link_match(api_client, lead_id, entry)`** | Moved out of `apply_import`: the link to the matched company, under the application's own account (ruling 33). |

A second single-row check, `already_known`, exists beside `KnownIndex` and is called only by a test (verified). The form does not use it.

The settings handed to those functions are the ones `import_templates.plan_settings` builds for an import without a template: the Lead Source chosen, *Enters at* Qualified, and *Qualified by* the person's name. `entry_status_for` then gives your rule by itself: Qualified with a website or an email, Unqualified with neither.

The rest is one new file, `campaigns/hand_entry.py`:

- `name_key(name)`: the comparison of decision 1.
- `same_name_leads(client, name)`: the leads with that key.
- `enter_lead(...)`: the steps below, in order.

The endpoint is `POST /campaigns/api/prospects`, in `campaigns/router.py`:

1. Check the person, the database and the Lead Source choice.
2. Check the website and email with `review.contact_changes`, the check the lead's page and the Review tab already use. It adds `https://` to a bare address. Without it, "n/a" typed as a website would make a lead Qualified.
3. `normalise`, then `_invalid_reason`.
4. Claim the form's token (see *One press, one lead*).
5. `same_name_leads`. Any lead the marketer has not already been shown stops here and the page asks.
6. `KnownIndex.build` with the one row, then `decide_row`.
7. `create_lead`, then record the new lead's id against the token, then `link_match`.
8. Record the action, and answer with the lead's id, its status and any match.

If step 7's link fails, the lead stands and the reason note still names the company. The failure is logged.

## Phone, website and address

- **Phone** is stored as text, up to 50 characters, as the import stores it. The form tidies it to (216) 555-0123. An unusual number is kept, never refused.
- **Website** gains `https://` when it has none; the import stores what the file holds. The match with a known company ignores that difference (verified: `core/crm_upsert.website_key`).
- **Address:** the state is chosen from a list, because the import's rule keeps only the first two letters and would turn "Texas" into "TE" (verified: `normalise`). A lead with an incomplete address is never put on a postcard (verified: `postcard.select_targets` and `audience.resolve_targets` both require a complete one). It becomes mailable when someone completes the address on the lead's page, because its address status is Usable from the start, as an imported lead's is.

## The same business name

**What is compared (decision 1, option B).** Both names in lower case, with "&" read as "and", punctuation removed, spaces closed up, and one company ending dropped: LLC, Inc, Incorporated, Corp, Corporation, Co, Ltd, Limited, LLP, LP or PLLC. A name that would become empty keeps its ending.

**Which leads.** Every lead with that business name, at any status, stopped ones and Converted ones included, wherever it is. The ZIP code is not part of the comparison, because you asked for the name; the question shows the city and ZIP code so the marketer can judge.

**How it is read.** As the signed-in person: the leads whose name starts with the first word typed, at most 1,000, plus one read for the exact name; then compared in the application. A very common first word could exceed 1,000, and then only the exact name is certain to be found. That the CRM's "starts with" search ignores capitals is inferred, and is checked in task 3.

**The answer counts only for the leads shown.** The page sends back the ids it showed. If another lead with the name has appeared since, the form asks again.

If this read fails, nothing is saved and the CRM message above is shown. The check cannot be skipped silently, because it is the only guard against a second lead.

## One press, one lead

- The form makes one token when it opens and sends it with every press.
- A new small table, `lead_by_hand`, holds the token, the person, the time and the lead's id. The token can be stored only once, so two presses a moment apart cannot both create a lead.
- A press whose token already has a lead gets that same lead back, with no second write and no second history entry.
- A press that failed before anything was written frees the token, so the next press works.
- If the CRM's answer was lost, the token is freed too, and the next press runs the name check, which finds the lead just made and asks. The same happens if the server stopped halfway; there the claim lapses after one minute.

The table is emptied by the nightly training reset, as the import's own tables are (`core/sandbox_reset.py`). The migration takes the next free number when it is built: 0074 is the last on main, and a branch of topic 141 already uses 0075 (verified).

## History

One entry in the action history, through `record_action`, in Marketing Management: **Lead Entered by Hand**, with the summary `Entered the lead "Riverside Bakery" by hand (Qualified)`, and for a Duplicate `Entered the lead "Riverside Bakery" by hand (Duplicate of the company Riverside Bakery LLC, by website)`. Its details hold each field written as `{"from", "to"}`, the match, and the ids of any same-name leads the marketer was shown. It appears under **Activity** on the lead's page without further work (verified: `leads.activity_rows`).

A lead entered by hand is not an import. It does not appear in the Imports history and has no **Undo this import**. One entered by mistake is set aside with **Disqualify**, like any other lead; no marketer can delete a lead today.

## The CRM change

One choice, "Entered by hand", added to the list *Lead Source* on the lead (`CProspect.leadSource`). A plan file, `scripts/plans/lead-by-hand-option.json`, applied with `scripts/apply_crm_plan.py`, a dry run first. It only adds. The pattern is `scripts/plans/member-application-options.json`.

- **Where:** the Association, then Cleveland's production, then each chapter that uses Marketing Management. Each needs your go. crm-test is left out, because it is to be shut down.
- **Boston** had none of Marketing Management's CRM changes on 12-05-26 (verified in the arc's `README.md`; not checked since). It gets this choice when it gets those.
- **Before the CRM has it:** decision 2. The page reads the choice from the CRM and shows the button within about a minute of the change, with no release.

**The leads report must learn the new choice.** Analytics' count of leads by Lead Source uses a fixed list in `campaigns/reporting.py`, so a new source would be missing from it. The plan adds "Entered by hand". The same list already lacks Newsletter signup and Member application (verified); adding them is a one-line repair, included in task 1.

## The rulings

Three rulings are touched, and the new one is written so that each still reads correctly.

- **Ruling 48.** Its last sentence, that staff screens create no lead, is marked "Drafted, not ruled" in `rulings.md` (verified). The root `CLAUDE.md` quotes it as settled. This request rules on it for one screen; every other staff screen stays as drafted.
- **Ruling 24** is changed. It says mentor, client and walk-up referrals enter only through the website forms. This was not in the kickoff.
- **Ruling 23** says "No single-entry partner referral": a partner who supplies names supplies a file. A partner who mentions one business can now be recorded by hand. A partner's list still comes as a file.

Rulings 33, 41, 42, 43, 50 and 88 stand unchanged and are followed.

**Proposed text, ruling 140** (139 is the last today), under the heading "Doug's ruling (12-22-26, on entering a lead by hand)":

> 140. **A marketer may enter one lead by hand.** Doug: "there is no way to add one business someone mentions in conversation." The **+ New lead** button on the Leads tab makes one lead, written as the signed-in person, with the Lead Source **Entered by hand** unless another is chosen. A business mentioned in conversation is an outside source, so ruling 41 holds. The lead follows the import's rules through the import's own code: a match with a known company or contact is saved as a Duplicate, never refused (rulings 12, 50, 85); no Company or Contact is made (ruling 43); with a website or an email it enters Qualified, on the judgement of the person who entered it, who is recorded as *Qualified by*; with neither it enters Unqualified (ruling 42). Only the business name is required. A business name the chapter already holds as a lead asks before a second is made. This settles the drafted last sentence of ruling 48: the other staff screens that create records still create no lead. It changes ruling 24: a person who wants help still comes through the website forms, but a business that is only mentioned may be entered by hand. It changes ruling 23 in the same way for one business a partner mentions; a partner's list is still a file. Standing cost: a lead entered with a website or an email counts as Qualified with no second person's review. (12-22-26)

**The root `CLAUDE.md`,** first bullet under *Cross-form behaviour*: replace "The staff screens that create records are not an outside source and create no lead (ruling 48)." with "The staff screens that create records are not an outside source and create no lead (ruling 48), except Marketing Management's **+ New lead**, which makes one by hand (ruling 140)."

## Tests

New file `tests/test_campaign_new_lead.py`.

The four you listed:

1. A lead with a website enters Qualified.
2. A lead with only a name enters Unqualified.
3. A lead matching a known company is saved and marked Duplicate (your "Already known"), and linked to the company.
4. A repeated lead name asks first, and nothing is written until the answer.

The others:

5. An email alone enters Qualified; a phone alone enters Unqualified.
6. The level: a name with an email gives Contactable, a website alone gives Identified, and no level is written where the ladder is off.
7. **The same row through the import and through the form gives the same lead**, field by field, apart from the Batch. This is the test that there is one copy.
8. Each of the three matches, a contact included; a known name without a ZIP code is not matched.
9. The name comparison: capitals, spaces, punctuation, "&", LLC and Inc.; a name that is only an ending; a different business is not matched; stopped and Converted leads are found.
10. A second lead is made after the answer; a third lead with the name, not yet shown, asks again.
11. Two presses with one token make one lead and one history entry, also when they run at the same moment.
12. A lost CRM answer, then a second press: the form asks, and makes no second lead.
13. The company link fails: the lead stands and is not made twice.
14. No address, part of an address, a bad ZIP code; a lead with part of an address is not selected for a postcard.
15. "n/a" as a website and a malformed email are refused in words.
16. A person outside the team gets 403, a caller from another team too, and a signed-out person 401.
17. The CRM without the choice: the button is absent and the endpoint refuses in words; with it, the button is there.
18. A Lead Source the form does not offer is refused.
19. The lead is created as the signed-in person; the company link is written under the application's account.
20. No Company, Contact, import batch or import row is made, and no lead code.
21. The leads report counts "Entered by hand".
22. The nightly training reset empties `lead_by_hand`.

Existing tests that must pass without being changed, as proof that the import behaves as before: `tests/test_campaigns.py`, `tests/test_campaign_import_templates.py`, `tests/test_campaign_ladder.py`. `tests/test_shared_address.py` gains this page in its list of address pages, and `tests/test_campaigns_one_page.py` must pass.

## The guide and the release notes

**`marketing-management.md`** (decision 3, option A), for marketers, written to UI-27: what a lead is; the Leads tab in brief; **Add one lead by hand**, step by step; what Qualified, Unqualified and Duplicate mean for the new lead; the question about a repeated name; what to do with a lead entered by mistake; and a line saying the other tabs are still to be written. It gets a row in `DOCUMENTATION-INDEX.md`.

**`training/association-training-guide.md`,** section 5.9.1: after "opens the list of businesses the chapter is reaching out to", one line naming the button. Its figure of 18 leads does not change.

**`campaigns/CLAUDE.md`:** one bullet on **+ New lead**, the shared functions and the token.

**The sentences for the release notes:**

> Marketing staff can now add one lead by hand: **+ New lead** on the Leads tab of Marketing Management. The training course "Marketing — finding and qualifying leads" will gain a step for it.

That course is still a draft (topic 156). The step is added to the draft there, not in this topic.

## Left out

- Editing a lead in the same form. The lead's page already does that.
- *Referred by*, *Assigned to* and notes on the form. All but the notes can be filled in on the lead's page straight after saving.
- Asking when another lead has the same website or email under a different name. You asked for the name only.
- Making a later import notice a lead entered by hand. It would change the import for every source. Without it, one business can end up as two leads and receive two postcards, as it can today when it arrives from two different sources.
- A saved draft of a half-typed form. **Cancel** asks first; closing the browser tab loses what was typed.

**Found while reading, not part of this topic.** In the import, a lead is created and then linked to its matched company. If the link fails, the lead exists but the import does not remember it, so applying again makes a second one (verified by reading `apply_import`; not seen to happen). The form avoids this by recording the lead first. Repairing the import is a separate small task, if you want it.

## Tasks for the coordinator

Tasks 1 and 2 go in one release. The arc allows one session at a time in `prds/prospect-marketing/` and `campaigns/`; topic 141 also has open branches in `campaigns/`.

1. **`server`.** Branch `feat/155-new-lead-server`.
   - **Delivers:** the shared functions, the endpoint, the token table and the CRM plan file.
   - **Files:** `campaigns/imports.py`, new `campaigns/hand_entry.py`, `campaigns/router.py` (the endpoint; the page already receives the CRM's Lead Source choices from `/fields`, verified), `campaigns/config.py` (`SOURCE_BY_HAND`, and the four sources the form offers), `campaigns/store.py`, a new migration in `alembic/versions/`, `core/sandbox_reset.py`, `campaigns/reporting.py`, new `scripts/plans/lead-by-hand-option.json`, new `tests/test_campaign_new_lead.py`.
   - `IMPORT_SOURCES` must not gain the new choice, or the import would offer it.
   - **Depends on:** Doug's approval of this plan.
   - **Checks:** the tests above, with the three existing files unchanged; the migration up and down on a local Postgres.
   - **Undo:** revert the commit. The empty table may stay.
   - **Stop for Doug:** none.
2. **`page`.** Branch `feat/155-new-lead-page`.
   - **Delivers:** the button, the form, the question and the messages, word for word as above.
   - **Files:** `campaigns/frontend/index.html` (the button; `address-paste.js` and `.css`, and `format.js` if the page does not have it), `campaigns/frontend/app.js`, `campaigns/frontend/styles.css`, `tests/test_shared_address.py`, a local copy script in `scripts/dev/`.
   - The form uses the shared pop-up (`CBMDialog`), whose `ask` gives the question in the foot. Where the shared pop-up is switched off, it uses the page's own pop-up, which today has no question in its foot and does not stop a second press of its Save (verified); both are added for this form.
   - **Depends on:** 1.
   - **Checks:** a local copy in a headless browser, wide and narrow, with the shared pop-up on and off: each message, a double press, a pasted address, the keyboard, a blocked new tab, and the button absent without the choice. Screenshots for Doug.
   - **Undo:** revert the commit.
   - **Stop for Doug:** the local copy's link, before release.
3. **`association`.** No branch.
   - **Delivers:** the choice on the Association's CRM, and the live check.
   - **Changes a system:** `lead-by-hand-option.json` on the Association's CRM, a dry run first, with Doug's go.
   - **Depends on:** 1 and 2 released.
   - **Checks,** by the tester, signed in as Mark Marketing: the button is absent before the change and there after it; a name only; a website; a known company from the training data; "marigold pet grooming llc" typed in small letters, against the training lead Marigold Pet Grooming; a double press; the lead's page and its Activity. The nightly reset removes the leads. The choice should survive the reset, because CRM settings are kept in files (inferred from `SANDBOX-RESET.md`); check the next morning.
   - **Undo:** remove the choice, after counting that no lead uses it.
   - **Stop for Doug:** the check's result.
4. **`documents`.** Branch `docs/155-new-lead-guide`.
   - **Files:** new `marketing-management.md`, `DOCUMENTATION-INDEX.md`, `training/association-training-guide.md`, `campaigns/CLAUDE.md`, `prds/prospect-marketing/rulings.md` (ruling 140 and its change log row), `prds/prospect-marketing/build-plan.md` (a short section pointing here, and its change log row). The coordinator alone edits the root `CLAUDE.md`, `CHANGELOG.md`, `OPEN-ITEMS.md` and the week's release notes, and tells topic 156 about the course step.
   - **Depends on:** Doug's approval for the ruling; task 2 for the guide.
   - **Checks:** every label in the guide matches the page.
   - **Undo:** revert the commit. The ruling is never removed, only followed by a later one.
   - **Stop for Doug:** the guide, to read.
5. **`chapters`.** No branch.
   - **Changes a system:** the same plan file on Cleveland's production, then on each chapter that uses Marketing Management and has the release. A dry run first, and Doug's go, for each.
   - **Depends on:** task 3 passed.
   - **Checks:** the dry run shows one change; afterwards a second dry run shows none, and the button is there for a member of the Marketing Admin Team. No test lead is made on a live chapter.
   - **Undo:** as task 3, while no lead uses the choice. After that, a release that removes the button.
   - **Stop for Doug:** each system.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-31-26 16:17 | Claude (Claude Code, finishing session 155) | Status line; Doug's four answers of 12-31-26 at his look at the page. |
| 0.1 | 12-22-26 13:13 | Claude (Claude Code, helper 155-new-lead-plan) | First version, for Doug's approval. |
