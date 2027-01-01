# 177 — the acceptances in the clean copy: run sheet

Last Updated: 01-01-27 12:45 · Revision 0.1 — change log at the end.

Topic 177-terms-at-first-sign-in, task 5 (`association-baseline`; rulings TS1 to TS7, decisions D1 to D8 in `prds/177-terms-at-first-sign-in-plan.md`). It is written both ways: part A adds steps to the night of topic 152 (`prds/152-clean-night-run-sheet.md`, revision 0.4, called "the 152 sheet" here); part B is a sitting of its own.

**What it does.** Every training person is recorded as having accepted the terms, and one training sign-in is not. Both facts are saved in the clean copy, so they are true every morning.

**Nothing here has been run.** The helper that wrote this sheet touched no live system. Lines marked *(worked out)* come from the scripts' source and a made-up CRM. When this was written the terms page did not exist: its words below are the plan's (D6) and must be read from the built page before Doug is given them.

Words used here. "The Association", "the clean copy", "the restore", "go and report" and "ask" mean what the 152 sheet says. "The field" is the date `cTermsAcceptedOn` on the CRM's Contact and User. "The switch" is `TERMS_AT_SIGN_IN` in System Settings. "To mark" a person is to record their acceptance.

## 1. Two halves, and what each needs

The work splits into two halves. They need different things, so each is decided by itself.

| | The marks | The page |
|---|---|---|
| **What is done** | The field is made; the training people are marked; the chosen sign-in gets a password | The switch goes on; each real administrator signs in and accepts |
| **Steps of part A** | A1, A2, A3, A6, A7, A9 | A4, A5, A8 |
| **What it needs** | This sheet's script and the CRM plan file in `~/Dropbox/Projects/cbm-client-intake`. **No release, no push.** | The release that holds the terms page, live at the Association, and the page passed by Doug |
| **What it risks** | Two new empty fields and about 48 plain writes to invented people. Nothing reads them while the switch is off | New code in front of every staff request, used live for the first time |

The marks alone are harmless and useful: saved tonight, they leave a later sitting only the page to do. The page without the marks is never done: every trainee would meet it every morning.

**What must be true by 6:30 PM, 01-01-27, to join tonight:**

1. *For the marks:* Doug's choice of the sign-in and his go (section 2); the branch `feat/177-baseline` and the file `crm-plans/terms-accepted.json` merged into the folder above, and their tests passed.
2. *For the page, also:* tasks 2 and 3 of the plan released, and the Association's health page reading that version; the page reviewed by Doug on a local copy; the setting's label and the page's words below checked against what was built; the release's migrations read for new tables (section 3, step j1).
3. **The push is finished before step c2.** The 152 sheet allows no push from step c2 to the end of step l6. A release that is late is not pushed during the night: the page waits for part B.

## 2. What needs Doug's go

His go 152.4 covers the 152 sheet only. These are new, and the coordinator gives the ask its number:

- **The sign-in left without an acceptance.** Proposed: **Tom Gold, `tom.gold@bma.test`** (section 6).
- **The field** on the Association's CRM: two dates, not required, not Read-only. No restore removes it; unused, it harms nothing.
- **The switch** at the Association, for the page half only. It stays on afterwards.

Marking invented people is undone by any restore until the copy is saved, and is covered by the same go.

## 3. Part A: the steps added to the 152 night

**If a step of this part stops, leave this part out and go on with the 152 night.** Nothing in the 152 sheet depends on it. Before going on: if the switch is on, turn it off (section 7).

**If step c2 is run a second time,** the password of A3, the acceptances of A5 and the marks of A7 are gone with it. Do those three again. The field and the switch stay.

The order, with each step's place in the 152 sheet:

| Step | Place in the 152 sheet | Half | Who |
|---|---|---|---|
| A1, A2 the field | After step e4, before f1 | Marks | Coordinator |
| A3 Tom Gold's password | After A2 | Marks | Doug |
| A4 the switch | After A3 | Page | Tester |
| A5 the administrators accept | After A4, about 8:20 PM | Page | Doug |
| A6, A7 the marks | After step h2, before i1 | Marks | Coordinator |
| A8 the page, seen | After step k3, before l1 | Page | Tester |
| A9 the last reading | After A8, before l1 | Marks | Coordinator |

Doug's two steps come early so that he is free long before 9:30 PM. They must come after step c2, which puts the sign-ins back.

### After step e4

**A1. Dry run of the field** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/apply_crm_plan.py crm-plans/terms-accepted.json
```

- **Expected:** the CRM line names `crm.businessmentorsassociation.org`; under WOULD CHANGE, two new date fields, one on Contact and one on User, and nothing else; a fingerprint. If the field was made earlier today: `Nothing to do`, and A2 is skipped.
- **Stop if:** another change is listed, or anything is under FAILED.
- **Undo:** Nothing changes, so nothing to undo.

**A2. Make the field** — go and report. Put A1's fingerprint in place of `FINGERPRINT`.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/apply_crm_plan.py crm-plans/terms-accepted.json --apply --expect FINGERPRINT
```

- **Expected:** `Applied and verified against the CRM's own metadata.`
- **Stop if:** anything under FAILED, or `Plan has moved`.
- **Undo:** none needed. Leave the fields; empty, nobody reads them. No restore removes them.

It comes before the capture for this reason: a field newer than the clean copy is emptied by every restore, so everyone would be unaccepted again each morning.

**A3. Tom Gold's password** — Doug, section 5, steps 1 to 7.

- **Expected:** `set`, then `accepted`.
- **Stop if:** anything else. The marks can go on without it, but nobody could then sign in as him to see the page.
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 7.

### Then, for the page half

**A4. Turn the switch on** — go and report, by the tester as `tester.admin@bma.test`.

- **Expected:** on `https://apps.businessmentorsassociation.org/setup/`, the setting for `TERMS_AT_SIGN_IN` *(its label is written in here once it is built)* set to On with the Reason `177 clean night`; its row then shows **On**. "Terms last changed on" stays empty. The tester's own session goes on undisturbed (D3).
- **Stop if:** the page says the CRM has no field, or the save is refused.
- **Undo:** the same setting, Off. It works at once.

**A5. The administrators accept** — Doug, section 5, steps 8 to 19.

- **Expected:** the page appears at each sign-in and lets him through after **Accept and continue**.
- **Stop if:** the page does not open the home page after the press. Turn the switch off (section 7) and go on with the 152 night without the page half.
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 7.

### After step h2

The marks come after (g) and (h), because those steps make the last training people.

**A6. Dry run of the marks** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/mark_terms_accepted.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected** *(worked out)*: `Date of acceptance: 2027-01-01`. `Training people: 20 sign-in(s), 28 member(s)`, then one `would mark` line for each of the 20 sign-ins and 28 Contacts, and none for a profile. `Left without an acceptance, on purpose: tom.gold@bma.test`, with no `would empty` line. Left as they are: Claudia Reinhart, Nora Quinn, Owen Pryce, Yusuf Karim. Five sign-ins under *Not touched*: `admin`, `crm.config`, the provisioning administrator, Doug Bower's and the support administrator's. `48 change(s).`
- **The 20 sign-ins:** the seventeen of step d3 less Tom Gold, Angela Fournier, Beatrice Nolan, Tester Admin and Tess Tester. If Angela Fournier's or Beatrice Nolan's sign-in is not on `bma.test`, it shows under *Not touched* instead. That is no stop: neither has a password, so nobody signs in as them.
- **Stop if:** a line begins `!`, `STOPPED`, or a name you do not know is among the `would mark` lines.
- **Undo:** Nothing changes, so nothing to undo.

**A7. Mark them, then read again** — go and report.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/mark_terms_accepted.py --env-file ~/.config/cbm-bma/bma.env --apply
```

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/mark_terms_accepted.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** `48 change(s).` and `Read back: nothing left to do.`; the second line then reads `0 change(s).`
- **Stop if:** `! not stored`, `STOPPED`, or the second line is not 0.
- **Undo:** the 09:00 UTC restore, or a second run of step c2; after step l5, section 7.

### After step k3, before l1

**A8. See the page as a trainee does** — read only, by the tester, for the page half.

- **Expected:** as `joe.mentor@bma.test`, the home page opens with no terms page. As `tom.gold@bma.test`, the terms page opens on `https://apps.businessmentorsassociation.org/` and also on `https://apps.businessmentorsassociation.org/mentorsessions/`; **Accept and continue** pressed without the tick says to tick first; **Sign Out** returns to the sign-in box. **Never tick and accept as Tom Gold.**
- **Stop if:** Joe Mentor meets the page, or Tom Gold does not.
- **Undo:** Nothing changes, so nothing to undo. If Tom Gold was accepted by mistake, run A7's first line again: it empties him.

**A9. The last reading before the capture** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/mark_terms_accepted.py --env-file ~/.config/cbm-bma/bma.env
```

- **Expected:** `0 change(s).` With the page half done, `admin` and Doug Bower's sign-in read `accepted 2027-01-01`, and every other real sign-in is one Doug has agreed may read `NOT ACCEPTED`. Without the page half, all five may read `NOT ACCEPTED`.
- **Stop if:** a change is listed (run A7 again), or `admin` or Doug Bower's sign-in reads `NOT ACCEPTED` after A5.
- **Undo:** Nothing changes, so nothing to undo.

### What else changes in the 152 sheet

| Its step | It says | With this part |
|---|---|---|
| Section 2, point 1 | Release 0.528.0 is enough | For the page half, the release that holds the page |
| Section 2, point 8 | No other script changes the CRM's fields during part (e) | A1 and A2 run only when e4 is finished |
| c1, l4 | 127 tables; 131 | The same. Two fields add columns, not tables |
| i3 | 197/211 | 198/213 *(worked out)*: both showcase Contacts gain the field; Joe Mentor's is filled, Dana Whitcomb's is rightly empty |
| j1 | 41 tables | The same if only topic 177 is released: its plan adds no table. Another topic in the same release may add one; read its migrations |
| a1, m1 | 72 and 74 record types; the table of totals | The same. `CActionLog`, which the table does not list, gains one row for each acceptance of A5, and `Note` may gain some |
| Section 5 | One hour | About 10 minutes more for the marks, 15 more for the page |
| Section 6 | The undo | **Turn the switch off first** (section 7) |
| Section 7 | The proof | The checks of section 8 here are added |

Nothing changes in the grant steps, the seeding scripts, the contact details (i1), the containment check (i2), the receipts (k1) or the deleted rows (l1, l2).

## 4. Part B: a sitting of its own

**When: Saturday 01-09-27, starting at 10:00 AM Eastern, which is 15:00 UTC.** That is after the morning's restore, and one week after the 152 night, the first morning that moves the dates by a whole week. Every training date is then as far ahead as on the night it was saved, so the training scripts need not run again. On another day they must: run parts (f), (g) and (h) of the 152 sheet again, after B3, with dates worked out for that day.

It needs about 45 minutes, and about 15 of Doug's at a time he chooses in the first half hour. Last safe start: 05:00 UTC, midnight Eastern. Never on 01-19-27 or 01-20-27, never on a chapter release day, and no push to `main` from B3 to B9.

It needs everything in section 1's list, and the clean copy of the 152 night in place. Every terminal step is on Doug's desktop computer (host name doug-System-Product-Name), in this folder:

```
cd ~/Dropbox/Projects/cbm-client-intake
```

One folder for the outputs, outside the repository:

```
mkdir -p ~/work/177-night
```

**B1. Copy and count every record** — read only.

```
uv run python scripts/sandbox/census_read.py --env-file ~/.config/cbm-bma/bma.env --out ~/work/177-night/before
```

- **Expected:** `74 record type(s) read; 32 refused or failed (named above).` `User` total 26.
- **Stop if:** a line begins `REFUSING`, or `User` is above 26 (ask whether that sign-in is wanted; B3 removes it).
- **Undo:** Nothing changes, so nothing to undo.

**B2. Keep the clean copy aside, and read its state** — go and report.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'test ! -e /var/lib/cbm-sandbox/golden-before-177 && cp -a /var/lib/cbm-sandbox/golden /var/lib/cbm-sandbox/golden-before-177 && ls -l /var/lib/cbm-sandbox/golden /var/lib/cbm-sandbox/golden-before-177'
```

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py status && tail -n 12 /var/log/cbm-sandbox-reset.log'
```

- **Expected:** two listings of four files, the same sizes; then the stamp of the 152 night, no hold, and the last run, of `2027-01-09T09:00`, ending `reset: complete`.
- **Stop if:** nothing prints from the first line (the folder exists already), the sizes differ, a hold is in force, or the last run has another date or end.
- **Undo:** delete the folder `golden-before-177`.

**B3. Restore, dry run then apply** — go and report.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py reset --shift-dates'
```

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'nohup python3 /usr/local/sbin/reset_crm_sandbox.py reset --apply --shift-dates > /root/177-night-restore.out 2>&1 < /dev/null & echo started'
```

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'cat /root/177-night-restore.out'
```

- **Expected:** `date shift: 1 whole week(s)` and `DRY RUN — nothing changed.`; then `started`; about twenty seconds later `reset: complete`.
- **Stop if:** the weeks are not 1, a newer table is named that holds training data (ask), or `ERROR`, `HELD` or `SKIPPED` appears.
- **Undo:** none needed; it is the morning's own restore.

**B4. The training dates are right** — read only.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/seed_training_data.py --env-file ~/.config/cbm-bma/bma.env --remove-finished-sessions
```

- **Expected** *(worked out)*: ten sessions `current`, at `2027-01-18 15:00:00`; `engagement status: 18 of 18 as listed`; `created: nothing`. Two `would re-date` lines, Bellweather Signage and Larkspur Provisions, are expected: they are half a day off. Leave them.
- **Stop if:** a `would move`, `would set` or `would delete` line. Then the scripts of parts (f), (g) and (h) must run again.
- **Undo:** Nothing changes, so nothing to undo.

**B5. The field, the password, the switch, the administrators** — steps A1 to A5 of section 3, in that order, word for word, with these differences. If the marks were saved on the 152 night, A1 reads `Nothing to do`, and A2 and A3 are skipped. The Reason in A4 is `177 clean copy`. Doug's steps are section 5's, and both his sign-ins then read `accepted` with that day's date.

**B6. The marks, and the page seen** — steps A6, A7, A8 and A9, word for word. If the marks were saved on the 152 night, A6 reads `0 change(s).` with the date `2027-01-08`, and A7 is skipped. If not, the date is `2027-01-08` and the count 48.

**B7. Receipts and deleted rows** — go and report.

```
uv run python scripts/sandbox/purge_crm_records.py --env-file ~/.config/cbm-bma/bma.env --only CIntakeSubmission
```

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py purge-deleted'
```

- **Expected:** `0 record(s) found, 0 deleted.`; then no deleted row, and `DRY RUN — nothing removed.` Nothing is erased in this sitting.
- **Stop if:** either finds a row (ask: erasing cannot be undone).
- **Undo:** Nothing changes, so nothing to undo.

**B8. Dry run of the capture** — read only.

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py baseline'
```

- **Expected:** the same number of record tables as step l4 of the 152 night read, 131 *(worked out)*. `DRY RUN — nothing written.`
- **Stop if:** another number: name the tables that differ before going on.
- **Undo:** Nothing changes, so nothing to undo.

**B9. Save the new clean copy, and prove it** — **ask** (Doug's go for this sitting).

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'nohup python3 /usr/local/sbin/reset_crm_sandbox.py baseline --apply > /root/177-night-capture.out 2>&1 < /dev/null & echo started'
```

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'cat /root/177-night-capture.out'
```

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'python3 /usr/local/sbin/reset_crm_sandbox.py status && python3 /usr/local/sbin/reset_crm_sandbox.py reset --shift-dates'
```

- **Expected:** `baseline: captured at` the sitting's stamp, no `ERROR`; then that stamp twice, no newer tables, `0 whole week(s)`, `DRY RUN`. Pushes to `main` may start again.
- **Stop if:** `ERROR`, no `captured at` line after a minute, or the old stamp.
- **Undo:** section 7.

**B10. Count again** — read only.

```
uv run python scripts/sandbox/census_read.py --env-file ~/.config/cbm-bma/bma.env --out ~/work/177-night/after
```

- **Expected:** B1's totals, except `CActionLog`, one more for each acceptance, and perhaps `Note`. Records a visitor made that morning are gone.
- **Stop if:** `User` is not 26, or `CIntakeSubmission` is not 0.
- **Undo:** Nothing changes, so nothing to undo.

## 5. Doug's part

*For the coordinator: this is longer than three steps, so Doug is given it as a runbook page, made from this text. Check the page's words, its button and the sign-in names on the Association first. Steps 1 to 7 are the marks half; steps 8 to 19 are the page half.*

**Before you start.** You are at your desktop computer (host name doug-System-Product-Name). Chrome is open there. Your password manager holds the Association passwords of Admin (`admin`) and Doug Bower (`doug.bower@mentorsassociation.org`). The coordinator has told you to begin: these steps are lost if they are done too early.

**Step 1. Open a terminal**

- **Where:** your desktop computer (host name doug-System-Product-Name).
- **Action:** press Ctrl+Alt+T.
- **You should see:** a terminal window whose prompt ends in `$`.
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the window for the next six steps.

**Step 2. Go to the project's folder**

- **Where:** that terminal.
- **Action:** paste the line below and press Enter.

```
cd ~/Dropbox/Projects/cbm-client-intake
```

- **You should see:** the prompt now names `cbm-client-intake`.
- **If not:** stop and paste the last lines shown.
- **What it does:** moves to the folder the scripts run in.

**Step 3. Start the script that sets Tom Gold's password**

- **Where:** the same terminal.
- **Action:** paste the line below and press Enter.

```
PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/sandbox/training_logins.py --env-file ~/.config/cbm-bma/bma.env --set-passwords --only tom.gold
```

- **You should see:** within about ten seconds, `password for tom.gold@bma.test (blank skips):`
- **If not:** stop and paste the last lines shown.
- **What it does:** asks for the password of the training sign-in that will meet the terms page every day.

**Step 4. Give the password**

- **Where:** the same terminal. Nothing shows as you type.
- **Action:** make a new password in your password manager under the name `tom.gold@bma.test`, paste it here, and press Enter.
- **You should see:** `again:`.
- **If not:** stop and paste the last lines shown.
- **What it does:** gives the script the password. Nothing is stored yet.

**Step 5. Give the same password again**

- **Warning:** this replaces any password Tom Gold has now. To undo it, run the line of step 3 again and give another password.
- **Where:** the same terminal. Nothing shows as you type.
- **Action:** paste the same password and press Enter.
- **You should see:** `set`.
- **If not:** if it says the two did not match, it asks for the password from the start. For anything else, stop and paste the last lines shown.
- **What it does:** stores the password in the CRM.

**Step 6. Start the script that gives the tester that password**

- **Where:** the same terminal.
- **Action:** paste the line below and press Enter.

```
uv run python scripts/tester/set_credentials.py --only tom.gold@bma.test
```

- **You should see:** a request for the password of `tom.gold@bma.test`.
- **If not:** stop and paste the last lines shown.
- **What it does:** lets the tester sign in as Tom Gold without asking you.

**Step 7. Give the same password to the tester**

- **Where:** the same terminal. Nothing shows as you type.
- **Action:** paste Tom Gold's password and press Enter.
- **You should see:** the word `accepted`.
- **If not:** stop and paste the last lines shown.
- **What it does:** tries the password once and stores it in the tester's private file.

**Checkpoint:** tell me "Tom Gold is set". If the coordinator has said there is no page tonight, you are finished here.

**Step 8. Open the applications**

- **Where:** Chrome, an ordinary window, a new tab.
- **Action:** paste the address below into the address bar and press Enter.

```
https://apps.businessmentorsassociation.org/
```

- **You should see:** the home page with a name at the top right, or the sign-in box. If it is the sign-in box, go to step 10.
- **If not:** stop and tell me exactly what you see.
- **What it does:** opens the Association's applications.

**Step 9. Sign out**

- **Where:** the same page, the menu under the name at the top right.
- **Action:** click **Sign Out**.
- **You should see:** the sign-in box, with Username and Password.
- **If not:** stop and tell me exactly what you see.
- **What it does:** ends the open session. The terms page comes only at a new sign-in.

**Step 10. Sign in as Admin**

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`.
- **Action:** paste the user name below into **Username**, put Admin's password into **Password**, and press **Sign in**.

```
admin
```

- **You should see:** the terms page, with one box to tick and the buttons **Accept and continue** and **Sign Out**.
- **If not:** stop and tell me exactly what you see.
- **What it does:** signs in with an administrator whose acceptance is not recorded yet.

**Step 11. Tick the box**

- **Where:** the terms page.
- **Action:** tick "I have read and agree to the Code of Conduct, Terms of Use, and Privacy Policy". Each name opens the document in a new tab, if you want to read it first.
- **You should see:** the tick.
- **If not:** stop and tell me exactly what you see.
- **What it does:** says that you accept.

**Step 12. Accept**

- **Warning:** this records your acceptance, with today's date, on the sign-in Admin. Tell me if you want it taken back.
- **Where:** the terms page.
- **Action:** click **Accept and continue**.
- **You should see:** the home page, with Admin at the top right.
- **If not:** stop and tell me the exact words shown.
- **What it does:** records the acceptance, which tonight's clean copy then keeps.

**Step 13. Sign out**

- **Where:** the home page, the menu under Admin at the top right.
- **Action:** click **Sign Out**.
- **You should see:** the sign-in box.
- **If not:** stop and tell me exactly what you see.
- **What it does:** makes room for your own sign-in.

**Step 14. Sign in as Doug Bower**

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`.
- **Action:** paste the user name below into **Username**, put Doug Bower's password into **Password**, and press **Sign in**.

```
doug.bower@mentorsassociation.org
```

- **You should see:** the terms page. If the home page opens at once, your acceptance is on record already: go to step 17.
- **If not:** stop and tell me exactly what you see.
- **What it does:** signs in with your own sign-in.

**Step 15. Tick the box**

- **Where:** the terms page.
- **Action:** tick "I have read and agree to the Code of Conduct, Terms of Use, and Privacy Policy".
- **You should see:** the tick.
- **If not:** stop and tell me exactly what you see.
- **What it does:** says that you accept.

**Step 16. Accept**

- **Warning:** this records your acceptance, with today's date, on your own sign-in. Tell me if you want it taken back.
- **Where:** the terms page.
- **Action:** click **Accept and continue**.
- **You should see:** the home page, with Doug Bower at the top right.
- **If not:** stop and tell me the exact words shown.
- **What it does:** records the acceptance, which tonight's clean copy then keeps.

**Step 17. Sign out**

- **Where:** the home page, the menu under Doug Bower at the top right.
- **Action:** click **Sign Out**.
- **You should see:** the sign-in box.
- **If not:** stop and tell me exactly what you see.
- **What it does:** ends the session.

**Step 18. Sign in as Admin again**

- **Where:** the sign-in box at `https://apps.businessmentorsassociation.org/`.
- **Action:** paste the user name below into **Username**, put Admin's password into **Password**, and press **Sign in**.

```
admin
```

- **You should see:** the home page at once, with no terms page.
- **If not:** if the terms page shows again, stop and tell me: the acceptance was not kept.
- **What it does:** proves the acceptance is remembered.

**Step 19. Leave the applications alone**

- **Where:** Chrome.
- **Action:** close the tab.
- **You should see:** the tab is gone.
- **If not:** stop and tell me exactly what you see.
- **What it does:** keeps anything new out of the clean copy. Do not open the applications or the CRM until I say the copy is saved.

**Checkpoint:** tell me whether step 12, step 16 and step 18 each ended on the home page.

## 6. The sign-in left without an acceptance

**Proposed: Tom Gold, `tom.gold@bma.test`.** An Active mentor with a member profile, a Contact and a sign-in, so he shows on both staff screens of task 4. Found by a search of the repository on 01-01-27: no course, no demonstration, no trainer's step and no standing tester check signs in as him. The guide names him once, in a list of mentors who may be offered, which the acceptance does not change. His profile's ticks stay, so Mentor Administration reads him as it does now.

One open check names him: the funder half of topic 111 (`OPEN-ITEMS.md` #111) adds him as an additional manager. Should it ever need him signed in, whoever does it accepts first, and the next morning he is without an acceptance again.

**The cost:** he needs a password the tester holds. The tester's tool keeps six training sign-ins and refuses any other, so `tom.gold@bma.test` must be added at the end of `TRAINING_SIGNINS` in `scripts/tester/credentials.py` before step 6 of section 5.

| Not proposed | Why |
|---|---|
| The six with a role (Joe Mentor, Kitty Cat, Mentor Admin, Partner Manager, Sally Sponsor, Mark Marketing) | Every course and sitting signs in as them |
| Matt Mentor | The co-mentor of the showcase client; named in the evaluation checks |
| Jim Beem | Approved, not Active, and the assigned mentor of Ashgrove Cabinetry. The second choice |
| Tony Tiger, Wally Walrus, Tommy Tranell | The guides point at their Last Assigned dates; the reset's own proofs have used the first two |
| Tara Bell, Victor Lane, Wendy Cho, Yusuf Adams, Zoe Grant | Doug ruled that they get no password (152.2) |
| Angela Fournier, Beatrice Nolan | No password; one is the only member who does not mentor |
| Tester Admin, Tess Tester | The testers sign in as them in most sittings |

Another choice needs one change: ` --leave-out jim.beem` at the end of every `mark_terms_accepted.py` line, and that name in section 5.

**Tess Tester is marked, like a training person.** Her mailbox is real, but she is the testers' invented member, so nobody real is spoken for. Left alone she would probably pass as well, because her registration form ticked the three consents (F6; not read on the live record). Marked, she does not depend on that, and a check of her email or calendar never starts with the page. The script finds her by her exact sign-in name, never by her domain, which real people share.

## 7. Undo

**The switch first, always.** With the switch on and the marks gone, every trainee meets the page every morning. As `tester.admin@bma.test`, on `https://apps.businessmentorsassociation.org/setup/`: the setting for `TERMS_AT_SIGN_IN`, Off, Reason `177 undone`. It lets everyone through at once. A restore never changes a setting, so this must be done by hand.

**Turn it off also when the night stops before the copy is saved** (step l5, or B9): the next restore then puts back a copy with no acceptances in it.

**After the 152 night's capture:** the switch off, then section 6 of the 152 sheet.

**After part B's capture** — ask:

```
ssh -i ~/.ssh/crm-bma root@104.131.180.52 'cp -a /var/lib/cbm-sandbox/golden /var/lib/cbm-sandbox/golden-177 && cp -a /var/lib/cbm-sandbox/golden-before-177/. /var/lib/cbm-sandbox/golden/ && python3 /usr/local/sbin/reset_crm_sandbox.py status'
```

Expected: the stamp of the 152 night. The field stays; empty, it harms nothing.

**If only the page is wrong,** turn the switch off and leave the copy alone. The marks are dates that nothing reads.

## 8. The next morning: the proof (after 10:05 UTC, 5:05 AM Eastern)

Go and report, added to section 7 of the 152 sheet. For part B the morning is Sunday 01-10-27.

1. **The marks held.** The dry run of A6 reads `0 change(s).`
2. **With the page half**, by the tester: `joe.mentor@bma.test` and `tester.admin@bma.test` go straight in; `tom.gold@bma.test` meets the page; the tester signs out without accepting.
3. **With the page half**, Doug: signs in as Admin and goes straight in. Only he can do this one.
4. **Mentor Administration**, as `mentor.admin@bma.test`: Joe Mentor reads Complete and Nora Quinn Incomplete, as before.

**The same day,** the coordinator writes the new stamp in `SANDBOX-RESET.md` and `training/demo-records.md`, and says in both which half was done.

## 9. An administrator whose acceptance is not in the clean copy

**They are asked again every day.** The restore at 09:00 UTC puts every sign-in back as the copy holds it. It also ends the CRM's open sessions. So at their first sign-in after 4:00 AM Eastern (5:00 AM in summer) they meet the page, tick, accept and go on. That holds until the next morning. Nobody is locked out, and no work is lost: the cost is one tick a day.

It ends only with a new clean copy that holds their acceptance. An administrator added later, or one who is away on the night, is in this position until then. The script lists them as `NOT ACCEPTED`; it never accepts for them.

On the night this applies to the support administrator, unless that person signs in and accepts between A5 and A9. `crm.config` and the provisioning administrator also read `NOT ACCEPTED`. Scripts use them directly with the CRM, where the page does not exist, so nothing breaks.

## 10. What the weekly move of dates does to an acceptance

The restore moves every date by the whole weeks passed since the copy was saved. The acceptances move too, all by the same number, so they stay one and the same date. That date is always between one and eight days old in the morning, never ahead of the day. The script takes the date the training people hold already, so a second run finds nothing to do in any week. A test counts twelve weeks of mornings with the reset script's own function.

**It makes an administrator's date untrue.** Doug's acceptance of 01-01-27 reads 01-08-27 a week later. On a training system that is acceptable. The true day is not kept there; a chapter's own system has no such move.

**"Terms last changed on" does not move,** because it is a setting. Two things follow at the Association:

- Set to a day after the training people's date, it asks everybody, trainees included, every morning.
- Within about a week the weekly move carries the acceptances past that day. Then, with nobody doing anything, only Tom Gold is asked.

So a test of that setting is done and emptied on the same day, and it is never left set at the Association.

## 11. Is joining tonight wise?

**The marks: yes, if checked by 6:30 PM.** They add about 10 minutes, use no new application code, and can be left out at any step without harm.

**The page: no, unless everything in section 1 is true with time to spare.** At 12:45 PM it was not built. It puts a new check in front of every staff request, and the same push carries it, switched off, to Cleveland's production. Hurrying that to meet an evening gains little, and its first live use would fall inside a night that three courses depend on.

**Recommendation: the marks tonight, the page on Saturday 01-09-27 with part B.** The cost is a second saved copy, about 45 minutes, and one more go from Doug. Until then the switch stays off and nobody meets the page. If the marks are not ready either, tonight's night runs without this sheet and part B does everything.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 01-01-27 12:45 | Claude (Claude Code, helper 177-baseline) | First version: the steps to add to the 152 night, the same as a sitting of its own, Doug's steps, the proposed sign-in. Nothing run against the Association. |
