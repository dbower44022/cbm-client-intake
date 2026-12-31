# Stage 14 — Bring in the staff

**Version:** 0.8  
**Last Updated:** 12-22-26 10:00  
**Generated from** `steps/stage-14.yaml` — do not edit this page; edit the YAML and re-render.

---

## Why this stage

Each member of the chapter's staff needs their own sign-in, on the team that opens the pages their job needs. Nobody is ever given an account by hand: every member of staff registers on the chapter's member form, accepts the terms and is reviewed. During setup the Association's support administrator reviews the first registrations; afterwards the chapter's Mentor Administration Team does. Mentors are not brought in here: they register on the volunteer form, and their accounts are created at the end of the records stage (step 15.9).

**Who:** The chapter's staff register; the Association reviews and approves them.  
**Time:** About five minutes for each person to register and ten minutes to approve each one, plus the time it takes everyone to sign in.  
**When this stage is done:** Bringing in the chapter's records and creating the mentor accounts (stage 15). The mentor administrator, brought in here, is the person who creates the mentor accounts.

**Before you start:**

- The CRM is built, with its teams and roles (stage 9)
- The applications are deployed (stage 11)
- The applications create mailboxes and sign-ins (chosen in step 8.6, confirmed in step 11.18). Without this, nobody can be approved.
- The member form's choices are in the CRM (step 9.10)
- The applications send the emails for choosing a password (switched on in step 11.15, proved in step 11.16). Without this, nobody can set a password.
- Work through the steps in this order: 14.1, then 14.3, then 14.2, then 14.4. Step 14.3 makes the account that step 14.2 signs in with.

**Steps in this stage:**

- 14.1 Agree who the first staff are and which teams each is on
- 14.2 Each member of staff registers, and the Association approves them
- 14.3 Confirm the administrator accounts are the agreed ones
- 14.4 Confirm every member of staff has signed in

---

## 14.1 Agree who the first staff are and which teams each is on

**Why:** A person's team decides which pages they can open, and the reviewer needs to know whom to expect, because anyone can open the member form.

**Who:** The chapter and the Association — the chapter writes the list; the Association checks it

**Finish first:**

- step 9.7 Apply the standard with one script

> This step has not yet been done on a real chapter. Follow it, and tell the Association anything that differs.

**Do this:**

1. Make a list with one line per member of staff, giving:
   - Their full name.
   - The personal email address they will register with.
   - Their team or teams, spelled exactly as below.
2. Choose each person's teams from these seven, spelled exactly as written:
   - Client Administration Team
   - Mentor Administration Team
   - Mentor Team
   - Partner Management Team
   - Sponsor Management Team
   - Marketing Admin Team
   - Analytics Admin Team
3. Give each person the fewest teams that cover their work. A person with two jobs gets two teams.
4. Put at least one person on the Mentor Administration Team. That team reviews every registration after setup.
5. Leave mentors off the list. They register on the volunteer form.
6. Leave the chapter's technical person off the list. Step 14.3 gives them an administrator account, which opens every page.
7. Have the chapter approve the list in writing and send it to the Association.
   *You should see:* A list of names, personal email addresses and teams, with the chapter's approval.

**Done when all of these are true:**

- A list names every member of staff, with their email address and their teams.
- At least one person on the list is on the Mentor Administration Team.
- The list is approved by the chapter.

**Note:** Mentors are not on this list. Their accounts are created from their mentor records, at the end of the records stage (step 15.9).

**How to check:** Every person on the list has a personal email address and at least one team, and somebody is on the Mentor Administration Team.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** Nobody on the Mentor Administration Team. The Association would then have to review every registration the chapter ever receives. Also, each person on the list takes one paid Google Workspace licence, so a long list raises the chapter's monthly bill.

---

## 14.2 Each member of staff registers, and the Association approves them

**Why:** Registering is how a person accepts the terms, and approval is how they get their mailbox and their sign-in on the right teams.

**Who:** The chapter and the Association — each person registers; the Association's support administrator reviews and approves

**Finish first:**

- step 9.10 Add the member form's two choices to the CRM
- step 14.1 Agree who the first staff are and which teams each is on
- step 14.3 Confirm the administrator accounts are the agreed ones

> This step has not yet been done on a real chapter. Follow it, and tell the Association anything that differs.

**Do this:**

1. Sign in at https://APP-ADDRESS/ with the Association's support administrator account, made in step 14.3. The first time, choose Forgot your password?, enter that account's email address under both Username and Email address, and press Email me a reset link. Then set a password from the email that arrives.
   *You should see:* The home page, with Mentor Administration, User Administration and System Settings among the applications. User Administration may be missing until the next action is done.
2. Open System Settings. On the Settings tab, find each of these by typing its name into Search settings, and switch on any that is off:
   - Provision mentor logins
   - Verify mailbox exists (the chapter's abbreviation is in the middle of this name; searching for mailbox exists finds it)
   - Create missing mailboxes, unless the chapter chose in step 8.6 to make its mailboxes by hand
   - Hold repeat volunteer applications
   - Member registration form
   - User Administration

   *You should see:* Each one reading On.
3. Open https://APP-ADDRESS/member/ in the browser.
   *You should see:* The form Become a Member. If the page is not found, Member registration form is still off.
4. Send each person on the list the address https://APP-ADDRESS/member/ and ask them to register, telling them to:
   - Use the personal email address on the list, not a chapter address.
   - Choose what fits best under How would you like to help?
   - Name the person at the chapter they have spoken to, in the box Tell us about yourself and who at the chapter you have spoken to.
5. Open Mentor Administration, and set the Type filter to Member.
   *You should see:* Each person who has registered, with the status Candidate.
6. Check each name against the list, then open the record and check its personal email address. Leave anyone who is not on the list as a Candidate, and ask the chapter about them.
7. In the record of a person who is on the list, open the Status tab. If the record shows an Edit button and no Status tab, press Edit instead; the same choices are in the window that opens.
   *You should see:* The heading Permission teams, and under it the line These teams are given when this person is approved.
8. Under Permission teams, tick exactly the teams the list gives this person.
9. Press Save teams. This is a separate button from Save changes.
   *You should see:* Teams saved. They are given when this person is approved.
10. Set Status to Accepted-Provisional and press Save changes. If a message says This record is still incomplete because training is not confirmed, press Save anyway.
    *You should see:* A window named Setting up the member's email account. It lists each part as it finishes: the mailbox made at the person's chapter address, then the status set to Provisional.
11. Before closing that window, look for a temporary password. If one is shown, copy it: it is not shown again. Give it to the person privately, by telephone, with their new chapter address. If the window says the password was emailed, there is nothing to pass on.
12. Press Close.
    *You should see:* The record again, with the status Provisional.
13. Ask the person to sign in at https://mail.google.com with their chapter address and the temporary password, and to choose their own password when Google asks.
    *You should see:* The person confirms their chapter mailbox opens.
14. Set Status to Approved and press Save changes. If the record has an Edit button, press Edit first to reach Status. Press Save anyway if the same message about training appears.
    *You should see:* A window named Setting up the member's login, ending with a line that says the login was created in the teams you ticked. The line also says a welcome email was sent. The CRM sends that one, and it may not arrive.
15. Press Close.
    *You should see:* The record again, with the status Approved.
16. Ask the person to set their password for the applications. They do not wait for the welcome email. At https://APP-ADDRESS/ they choose Forgot your password?, enter their chapter address under both Username and Email address, and press Email me a reset link.
17. The person opens the email in their chapter mailbox, follows Choose your password, and sets one. The link works once, for two hours.
    *You should see:* The person signs in at https://APP-ADDRESS/ with their chapter address.
18. Do the same for the next person on the list, from checking their name.

**Done when:** Every person on the list has registered and is Approved, with a chapter mailbox and a sign-in on their teams.

**Note:** A partner or funder manager needs nothing more. Their approved record is the one Partner Management and Funder Management offer when a manager is chosen. A member of staff who later wants to mentor fills in the volunteer form. Submission Admin holds it, and offers Add mentoring to the existing profile.

**How to check:** Each person signs in to the applications and sees the applications for each of their teams, and no other team's.

**If it didn't work:**

- A message says This member was not approved and that no teams are chosen: tick their teams under Permission teams, press Save teams, then approve again.
- A message says the teams you ticked are not saved yet: press Save teams, then approve again.
- Permission teams shows Team assignment isn't configured on this server: Provision mentor logins is off. Switch it on in System Settings, then open the record again.
- The window says the mailbox does not exist: the chapter makes its mailboxes by hand. Create it at exactly the address the window names, the way step 4.11 does, then save the same status again.
- The window says the email account could not be created: the Google permission to create users is missing. Check step 10.3.
- A person signs in and sees no applications: a team with no role attached gives its members no access. Check step 9.7 before blaming the account.
- No email for choosing a password arrives: the page never says whether the address was right. Check that the chapter address was typed the same in both boxes, then the spam folder, then the settings in step 11.15.
- Anything else: stop, and ask the Association before going on.

**What usually goes wrong:** A person registering twice. The second registration is held in Submission Admin, and no second record is made. Discard it there, and carry on with the first. This works only while Hold repeat volunteer applications is on.

---

## 14.3 Confirm the administrator accounts are the agreed ones

**Why:** The chapter holds ultimate authority over its own technology (Association ruling 1), so its own technical person needs an administrator account, and nobody else should hold one who is not on the agreed list.

**Who:** The chapter and the Association — the Association makes the chapter's administrator account by script; the chapter's technical person sets its password

**Finish first:**

- step 2.4 Agree the access the Association will hold

> This step has not yet been done on a real chapter. Follow it, and tell the Association anything that differs.

**Do this:**

1. Write the agreed administrators into a private file on the computer that runs the scripts, never into the repository. The repository is public, so names and email addresses are kept off GitHub (Doug's ruling 130.8). The file is ~/.config/cbm-admins/administrators-SHORT-LABEL.yaml, one per chapter, and holds no passwords. It names each agreed administrator by role. An example with invented values is at the top of scripts/accounts/make_admins.py. Write in it:
   - A line technical_person: and below it, each indented by two spaces, a line name: with the chapter's technical person's full name and a line email: with their chapter email address.
   - A line support_administrator: and below it the same two lines for the Association's support administrator.

   *You should see:* The file lists the chapter's technical person and the Association's support administrator, as agreed in step 2.4.
2. Make the file readable by you only. Type the line below and press Enter:
   - chmod 600 ~/.config/cbm-admins/administrators-SHORT-LABEL.yaml
3. Go to the client intake software's folder. Type the line below and press Enter:
   - cd ~/Dropbox/Projects/cbm-client-intake
4. Run the script without changing anything, to see what it would do. Type the line below and press Enter:
   - uv run python scripts/accounts/make_admins.py --values prds/chapter-network/chapters/SHORT-LABEL-values.yaml --admins ~/.config/cbm-admins/administrators-SHORT-LABEL.yaml

   *You should see:*

   - One line per agreed administrator: ok when the person already has an account, would create when they do not
   - One line, starting differs, for each other Admin account on the CRM that is not on the agreed list. The CRM's installer account admin, the configuration administrator crm.config and the provisioning account SHORT-LABEL.provision are not listed.
5. Make the missing accounts. Type the line below and press Enter:
   - uv run python scripts/accounts/make_admins.py --values prds/chapter-network/chapters/SHORT-LABEL-values.yaml --admins ~/.config/cbm-admins/administrators-SHORT-LABEL.yaml --apply

   *You should see:* Each missing administrator reported made: type Admin, active, the chapter email address as user name and email, no team, no role and no password.
6. The chapter's technical person opens https://APP-ADDRESS/, chooses Forgot your password?, enters their chapter email address under both Username and Email address, and presses Email me a reset link. They set their own password from the email that arrives. The applications send it (step 11.15). Nobody else ever knows the password.
   *You should see:* The technical person signs in to the applications with their new password.
7. For each account the script listed as differs and not on the agreed list, ask the chapter whether it should be an administrator. The script never changes one. Change it to Regular in User Administration only if the chapter says so.

**Done when:** The administrator accounts are the agreed ones: the chapter's own technical person's, the Association's own, and the account the applications use to create logins. Chapter staff hold ordinary accounts.

**How to check:** Run without --apply, the script reports every agreed administrator ok and lists no other Admin account the chapter has not agreed.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** A field or a role changed directly in the CRM with an administrator account. It breaks the one-application rule (step 2.3); the next release may undo it, and the conformance check reports it. The change goes through a feature request instead.

---

## 14.4 Confirm every member of staff has signed in

**Why:** A person who has not signed in may have missed the email for choosing their password.

**Who:** The chapter and the Association — the chapter chases; the Association checks

**Finish first:**

- step 14.2 Each member of staff registers, and the Association approves them

> This step has not yet been done on a real chapter. Follow it, and tell the Association anything that differs.

**Do this:**

1. Sign in at https://APP-ADDRESS/ with the Association's support administrator account, and open User Administration.
   *You should see:* The list of accounts.
2. Open each person on the staff list. On the Details tab, under Sign-in and record, read Last access.
   *You should see:* A date and time for a person who has signed in. It is empty for a person who has not.
3. Tick off every person on the staff list who has a date there.
   *You should see:* Every person on the list ticked.
4. Chase anyone not ticked. Ask them to check the spam folder of their chapter mailbox first. To have the email sent again, they open https://APP-ADDRESS/, choose Forgot your password?, enter their chapter address under both Username and Email address, and press Email me a reset link.

**Done when:** Each member of staff has signed in at least once and set their own password.

**How to check:** No account on the list has an empty Last access.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** The email for choosing a password going to spam, because the chapter's sending address is new. Ask each person to check spam before sending it again.

---

## Change log

| Version | Date | Change |
|---|---|---|
| 0.8 | 12-22-26 10:00 | Nobody waits for the CRM's welcome email, which a new chapter's CRM may not be able to send. In steps 14.2, 14.3 and 14.4 each person chooses Forgot your password?, and the applications send the email (step 11.15). |
| 0.7 | 12-22-26 09:57 | Step 14.3 no longer waits for step 14.2, and step 14.2 waits for step 14.3, because step 14.3 makes the account that approves the staff. Step 14.2 also waits for step 9.10, and has the reader switch on Hold repeat volunteer applications, so nobody gets a second record. |
| 0.6 | 12-22-26 09:53 | No staff account is made by hand (topic 130, prds/130-member-registration-plan.md, ruling MR8). The stage is renamed from "Create the staff accounts" to "Bring in the staff". Step 14.1's list gives personal email addresses and names at least one person for the Mentor Administration Team. Step 14.2 is rewritten: each person registers on the member form, and the Association's support administrator chooses their teams and approves them in Mentor Administration, which makes the mailbox and the sign-in. Step 14.4 reads the last sign-in in User Administration, not in the CRM. Step 14.3 is unchanged. |
| 0.5 | 12-20-26 01:51 | Step 14.3 makes the agreed administrator accounts by script, scripts/accounts/make_admins.py, dry run first, never in the CRM's Users screen (topic 130: no account is made by hand). The agreed list is a private file on the computer that runs the script, ~/.config/cbm-admins/administrators-SHORT-LABEL.yaml, never the repository (Doug's ruling 130.8, 12-20-26). The technical person sets their own password through Forgot your password?. The script flags every other administrator account and changes none. |
| 0.4 | 11-07-26 15:21 | Corrected while the Business Mentors Association is set up as a chapter (plan association-setup-plan.md, approved by Doug 11-07-26): "the central support organization" is now "the Association", and "the central committee" is "the central technical committee". Step 14.3 becomes "Confirm the administrator accounts are the agreed ones" (Association ruling 1): the chapter's own technical person holds an administrator account. The stage summary follows. |
| 0.3 | 09-23-26 20:40 | References to stage 9 follow its renumbering from twenty steps to nine (stage 9 version 0.11). |
| 0.2 | 09-19-26 00:15 | Every action made precise (Doug, 09-19-26): the seven team names as written, the exact user fields to fill in, the administrator filter, and the Auth Log check. Unchecked EspoCRM labels are marked as unchecked. |
| 0.1 | 09-18-26 17:20 | First version as data, converted from the methods for creating the staff accounts (5-Methods-Form-Accounts-Checks.md, version 0.4) with the step list's finishing tests. |
