# Stage 14 — Create the staff accounts

**Version:** 0.5  
**Last Updated:** 12-20-26 01:51  
**Generated from** `steps/stage-14.yaml` — do not edit this page; edit the YAML and re-render.

---

## Why this stage

Each member of the chapter's staff needs their own account to use the applications, on the team that opens the pages their job needs. Only an administrator can create an account. During setup the Association does this from a list the chapter approves; afterwards the chapter's own technical person can, with the administrator account step 14.3 gives them. Mentors are not created here: their accounts come from their mentor records at the end of the records stage (step 15.9).

**Who:** The Association, from a list the chapter writes and approves.  
**Time:** About an hour for a dozen staff, plus the time it takes everyone to sign in.  
**When this stage is done:** Bringing in the chapter's records and creating the mentor accounts (stage 15). The mentor administrator's account, created here, is what creates the mentor accounts.

**Before you start:**

- The CRM is built, with its teams and roles (stage 9)
- The applications are deployed (stage 11)
- Each member of staff has a mailbox on the chapter's domain (step 4.11)

**Steps in this stage:**

- 14.1 Agree which staff get an account and which team they are on
- 14.2 Create the staff accounts
- 14.3 Confirm the administrator accounts are the agreed ones
- 14.4 Confirm every member of staff has signed in

---

## 14.1 Agree which staff get an account and which team they are on

**Why:** A person's team decides which pages they can open, so the list has to be right before any account exists.

**Who:** The chapter and the Association — the chapter writes the list; the Association checks it

**Finish first:**

- step 9.7 Apply the standard with one script

**Do this:**

1. Make a list with one line per member of staff, giving:
   - Their full name.
   - Their chapter email address, on the chapter's own domain.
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
4. Leave mentors off the list.
5. Have the chapter approve the list in writing.
   *You should see:* A list of names, chapter email addresses and teams, with the chapter's approval.

**Done when all of these are true:**

- A list names every member of staff, with their email address and their team.
- The list is approved by the chapter.

**Note:** Mentors are not on this list. Their accounts are created from their mentor records, at the end of the records stage (step 15.9).

**How to check:** Every person on the list has a chapter email address and at least one team.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** A personal email address on the list. Members of the chapter are addressed at their chapter address only. A personal address causes duplicate calendar invitations and mail going to the wrong place.

---

## 14.2 Create the staff accounts

**Why:** Each person needs an ordinary account on the right team before they can use the applications.

**Who:** The Association

**Finish first:**

- step 14.1 Agree which staff get an account and which team they are on

**Do this:**

1. Sign in to the CRM at https://CRM-ADDRESS as the Association's administrator, and open Administration, then Users.
2. For each person on the list, choose Create User and fill in:
   - User Name: their chapter email address
   - Type: Regular. Never Admin.
   - First Name and Last Name: from the list
   - Email: their chapter email address
   - Teams: the teams from the list
   - Default Team: their first team
   - Roles: leave empty. Permissions come from the teams.

   *You should see:* The user saved. These field labels are EspoCRM's standard ones and have not been checked on the chapter's version.
3. Set a password and send it to the person. EspoCRM's user screen offers to generate a password and email the person their sign-in details; use that option. Its exact label has not been checked.
   *You should see:* The person receives an email with their user name and a sign-in link.
4. For a partner or funder manager, also open https://APP-ADDRESS/mentoradmin/, create a mentor profile for them, and fill in its CBM email field with exactly their user name before saving. The software then links the existing account instead of creating a second one.
   *You should see:* The mentor profile linked to their existing account, with no second account created.

**Done when:** Every person on the list has an account in the CRM on the right team.

**How to check:** Each person signs in to the applications and sees a tile for each of their teams, and no others.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** Two known failures. A team with no role attached gives its members no access at all; check step 9.7 before blaming the account. And a partner or funder manager with no mentor profile cannot be chosen as a manager, because the pages that choose one list mentor profiles, not accounts.

---

## 14.3 Confirm the administrator accounts are the agreed ones

**Why:** The chapter holds ultimate authority over its own technology (Association ruling 1), so its own technical person needs an administrator account, and nobody else should hold one who is not on the agreed list.

**Who:** The chapter and the Association — the Association makes the chapter's administrator account by script; the chapter's technical person sets its password

**Finish first:**

- step 14.2 Create the staff accounts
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
6. The chapter's technical person opens https://APP-ADDRESS/, chooses Forgot your password?, enters their chapter email address, and sets their own password from the email the CRM sends. Nobody else ever knows it.
   *You should see:* The technical person signs in to the applications with their new password.
7. For each account the script listed as differs and not on the agreed list, ask the chapter whether it should be an administrator. The script never changes one. Change it to Regular in User Administration only if the chapter says so.

**Done when:** The administrator accounts are the agreed ones: the chapter's own technical person's, the Association's own, and the account the applications use to create logins. Chapter staff hold ordinary accounts.

**How to check:** Run without --apply, the script reports every agreed administrator ok and lists no other Admin account the chapter has not agreed.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** A field or a role changed directly in the CRM with an administrator account. It breaks the one-application rule (step 2.3); the next release may undo it, and the conformance check reports it. The change goes through a feature request instead.

---

## 14.4 Confirm every member of staff has signed in

**Why:** An account nobody has used is an account with a password somebody else may still know.

**Who:** The chapter and the Association — the chapter chases; the Association checks

**Finish first:**

- step 14.2 Create the staff accounts

**Do this:**

1. In the CRM, open Administration, then Auth Log. It records every sign-in by user name. The label is EspoCRM's standard one and has not been checked on the chapter's version.
2. Tick off every person on the staff list who appears there with a successful sign-in.
   *You should see:* Every person on the list ticked.
3. Chase anyone not ticked. Ask them to check their spam folder first. A person who lost their welcome email opens https://APP-ADDRESS/ and chooses Forgot your password?

**Done when:** Each member of staff has signed in at least once and set their own password.

**How to check:** No account on the list has a blank last sign-in date.

**If it didn't work:** Stop, and ask the Association before going on.

**What usually goes wrong:** The welcome email going to spam, because the chapter's sending address is new. Ask each person to check spam before re-sending.

---

## Change log

| Version | Date | Change |
|---|---|---|
| 0.5 | 12-20-26 01:51 | Step 14.3 makes the agreed administrator accounts by script, scripts/accounts/make_admins.py, dry run first, never in the CRM's Users screen (topic 130: no account is made by hand). The agreed list is a private file on the computer that runs the script, ~/.config/cbm-admins/administrators-SHORT-LABEL.yaml, never the repository (Doug's ruling 130.8, 12-20-26). The technical person sets their own password through Forgot your password?. The script flags every other administrator account and changes none. |
| 0.4 | 11-07-26 15:21 | Corrected while the Business Mentors Association is set up as a chapter (plan association-setup-plan.md, approved by Doug 11-07-26): "the central support organization" is now "the Association", and "the central committee" is "the central technical committee". Step 14.3 becomes "Confirm the administrator accounts are the agreed ones" (Association ruling 1): the chapter's own technical person holds an administrator account. The stage summary follows. |
| 0.3 | 09-23-26 20:40 | References to stage 9 follow its renumbering from twenty steps to nine (stage 9 version 0.11). |
| 0.2 | 09-19-26 00:15 | Every action made precise (Doug, 09-19-26): the seven team names as written, the exact user fields to fill in, the administrator filter, and the Auth Log check. Unchecked EspoCRM labels are marked as unchecked. |
| 0.1 | 09-18-26 17:20 | First version as data, converted from the methods for creating the staff accounts (5-Methods-Form-Accounts-Checks.md, version 0.4) with the step list's finishing tests. |
