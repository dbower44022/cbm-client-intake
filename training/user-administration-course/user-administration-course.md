# User Administration — the CRM's user accounts, for administrators

Last Updated: 12-14-26 00:50 · Revision 0.4 — see change log at the end.

A tour of User Administration for a chapter's CRM administrators: the list of accounts, what one account's four tabs say, making, editing and removing an account, the list of logins and their Contacts, and the account health report. It takes about 30 minutes. Every screen is explained in the guide, *User Administration — administrator guide*.

**You take this course on your own chapter, signed in as yourself.** Only a CRM administrator can open User Administration, so there is no training sign-in for it. Nothing you do changes a real person's account: section 3 makes one test account, changes it and deletes it.

**Status.** Draft (plan phase 5, 12-04-26), not yet run by a test user.

Every value to type is in its own box. Copy it and paste it rather than typing.

## For the trainer

**Once, by an administrator** (in **System Settings**, the Settings tab), check that **User Administration** and **Training courses** read On.

## Before you start

**You need:**

- Chrome. A normal window is fine: you use your own sign-in throughout, both for this course and for the exercises.
- Your own CRM administrator sign-in for your chapter.
- Your initials. You put them on the test account, so it is plainly yours.
- About 30 minutes.

## 1. Open the page

### 1.1 Open User Administration

- **Where:** Chrome, a new tab, the address bar.
- **Action:** paste the address below and press Enter.

```
{{app_url}}/users/
```

- **You should see:** the page *User Administration*, with *Signed in as* and your name at the top right, and a grid of accounts with the columns Name, User name, Email, Status, Type and Teams. If a sign-in page appears, sign in as yourself first.
- **If not:** if the page says it is for CRM administrators only, your account is not an administrator: stop and tell the trainer.
- **What it does:** opens the page every account is managed from. The list opens on the active accounts.

### 1.2 Show every account

- **Where:** User Administration, the **Show** list above the grid.
- **Action:** choose the entry below.

```
All accounts
```

- **You should see:** active and inactive accounts together, and a count of accounts to the right of the search box.
- **If not:** if the grid is empty, stop and tell the trainer.
- **What it does:** the Show list also narrows the grid to administrators, regular accounts, portal users or API users.

**Checkpoint:** type the number of accounts the count shows.

## 2. Read one account: your own

### 2.1 Find and open your own account

- **Where:** User Administration, the **Search** box.
- **Action:** type your own user name, then click your row.
- **You should see:** your account's page: your name, the chips *Administrator* and *Active*, the buttons **Edit** and **Other actions ▾** at the right, and four tabs: Details, Permissions, The person, Preferences.
- **If not:** if no row matches, search for your last name instead.
- **What it does:** every account's page has the same four tabs.

### 2.2 Read the Details tab

- **Where:** your account's page, the **Details** tab.
- **Action:** read the fields, and find **Contact**.
- **You should see:** every field of the account, laid out as the CRM lays it out. **Contact** names your own Contact, or says why there is none (for example *No mentor profile carries this login*).
- **If not:** if Contact reads only a dash, tell the trainer the version in the page's footer.
- **What it does:** the Contact is found through your mentor profile; the guide's section 7 explains how.

### 2.3 Read the Permissions tab, and compare

- **Where:** your account's page, the **Permissions** tab.
- **Action:** read the first few record types. Then, in **Compare with another account**, type two letters of a mentor's name and click the mentor.
- **You should see:** for each record type, what the account may read, edit, create and delete, in words, and the role each comes from. With a mentor chosen, a second column shows what the mentor may do, and a line under the heading sums up the difference.
- **If not:** if no mentor is offered, type two letters of any other person's name.
- **What it does:** this is the CRM's own answer, the same as its Access dialog. It is how you see why one person can do something another cannot, without signing in as them.

### 2.4 Read The person tab

- **Where:** your account's page, **The person** tab.
- **Action:** read each line.
- **You should see:** your own Contact, your mentor profile (and whether its CBM email matches your user name), your Google Workspace mailbox, your Drive folders and any open login faults.
- **If not:** a line that says it could not be read is not your fault: note it for the trainer.
- **What it does:** shows what this account is tied to in the chapter, which the CRM's own screen does not know.

**Checkpoint:** type what the Login faults line on The person tab says.

## 3. Make, change and remove a test account

### 3.1 Start a new account

- **Where:** your account's page, the **Back to the list** button; then the list.
- **Action:** click **Back to the list**, then click **New account**.
- **You should see:** the form *New account*, with the boxes Name and sign-in, Email addresses and phone numbers, Teams and Access Control, and The person's sign-in.
- **If not:** if a red message appears, stop and tell the trainer its words.
- **What it does:** the same form makes and edits an account. A person's account is never made here: people join through the registration form, and Mentor Administration makes their sign-in.

### 3.2 Give the user name

- **Where:** the New account form, **Name and sign-in**, the **User name** box.
- **Action:** type the text below, then your initials in lower case, with no space.

```
zz.course.
```

- **You should see:** the User name box reads, for example, zz.course.db.
- **If not:** clear the box and type it again.
- **What it does:** the zz at the front sorts the test account to the end of the list; your initials make it yours.

### 3.3 Give the last name

- **Where:** the New account form, **Name and sign-in**, the **Last name** box.
- **Action:** type the text below, then a space and your initials in capitals.

```
Course Test
```

- **You should see:** the Last name box reads, for example, Course Test DB.
- **If not:** clear the box and type it again.
- **What it does:** a last name is the one name the CRM requires.

### 3.4 Do not email a sign-in

- **Where:** the New account form, the box **The person's sign-in**.
- **Action:** untick **Email the sign-in to the person**.
- **You should see:** the box is unticked.
- **If not:** if there is no such box, stop and tell the trainer.
- **What it does:** a test account needs no password. Ticked, the CRM makes a password and emails it to the account's email address.

### 3.5 Save the new account

- **Where:** the New account form, the box **Teams and Access Control**; then the foot of the form.
- **Action:** tick **Not a person: no mailbox and no member record**, then click **Save**.
- **You should see:** the new account's page: Course Test and your initials, the chips *Regular* and *Active*.
- **If not:** if a message says a person joins through the registration form, the tick is missing: tick it and click Save again. If a red line names a missing value, give it and click Save again.
- **What it does:** makes the account in the CRM with your sign-in, and records it in the action history. The tick says the test account is not a person; without it nothing is made.

### 3.6 Edit it

- **Where:** the test account's page, the **Edit** button.
- **Action:** click **Edit**. In **Name and sign-in**, in the **Title** box, type the text below, then click **Save**.

```
Course exercise
```

- **You should see:** the account's page again, with a green line beginning *Saved:* that names title.
- **If not:** if it says *Nothing was changed*, the Title box was not changed: try again.
- **What it does:** only what you change is sent to the CRM, and the old and new values are recorded.

### 3.7 Deactivate it

- **Where:** the test account's page, the **Other actions ▾** button.
- **Action:** click **Other actions ▾**, then **Deactivate**. Read the pop-up, then click **Deactivate** in it.
- **You should see:** the pop-up says the account is deactivated; after you close it, the chip reads *Inactive*.
- **If not:** if a red line appears in the pop-up, stop and tell the trainer its words.
- **What it does:** deactivating is the normal way an account ends: the person can no longer sign in, and their records and history stay.

### 3.8 Delete it

- **Where:** the test account's page, the **Other actions ▾** button.
- **Action:** click **Other actions ▾**, then **Delete**. Read the pop-up, then click **Delete it for good**.
- **You should see:** the pop-up says the account is deleted, and the list returns without it.
- **If not:** if the pop-up says the account cannot be deleted, read its reason to the trainer and click **Cancel**: the account stays deactivated, which is harmless.
- **What it does:** only an account that never signed in and holds no record can be deleted. Every other account is deactivated instead.

**Checkpoint:** type the user name you gave the test account.

## 4. Logins and their Contacts

### 4.1 Open the list of logins and their Contacts

- **Where:** User Administration's list, the **Other actions ▾** button beside New account.
- **Action:** click **Other actions ▾**, then **Logins and their Contacts**.
- **You should see:** the page *Logins and their Contacts*: every account, its Contact or why it has none, and where the account's name or phone differs from the Contact's; above them, a line saying whether copying is on.
- **If not:** if it says linking logins is not switched on, read the guide's section 7 instead and go on to section 5.
- **What it does:** each person's account is linked to their own Contact, and, with copying on, the Contact's name and phone are copied to the account.

### 4.2 Read the accounts with no Contact

- **Where:** Logins and their Contacts, the **Show** list.
- **Action:** choose the entry below and read the Link column.

```
Logins with no Contact
```

- **You should see:** each account with no Contact and why: *Not a person's login*, no mentor profile, or a login-integrity fault.
- **If not:** if the grid is empty, every account is linked.
- **What it does:** an account is linked only when its mentor profile agrees; anything else is left for a person to look at.

**Checkpoint:** type whether the line above the grid says copying is on or off.

## 5. Account health

### 5.1 Open Account health

- **Where:** Logins and their Contacts, **Back to the list**; then the list's **Other actions ▾** button.
- **Action:** click **Back to the list**, then **Other actions ▾**, then **Account health**.
- **You should see:** after a few seconds, the page *Account health* with five sections, each with its fix written under its title.
- **If not:** if it takes more than a minute, or a red line appears, tell the trainer.
- **What it does:** lists standing problems with the accounts. It changes nothing.

### 5.2 Read the administrators

- **Where:** Account health, the section **Administrator accounts**.
- **Action:** find your own account.
- **You should see:** your account, Active, with a last sign-in of today.
- **If not:** if your last sign-in is not today, tell the trainer.
- **What it does:** every administrator account can do anything in the CRM, so each one should be one you expect. The **Kind** column tells a person's account from a program's sign-in, such as the application's provisioning sign-in, which must stay as it is.

**Checkpoint:** type the number of problems the count line at the top shows.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.4 | 12-14-26 00:50 | Claude (Claude Code) | Step 3.5 ticks *Not a person* before Save: New account no longer makes a person's account. No step was added or renumbered. |
| 0.3 | 12-10-26 03:55 | Claude (Claude Code) | The setup for the trainer and the administrator moved out of Before you start into a folded For the trainer section (UI-STANDARDS.md UI-27). No step changed. |
| 0.2 | 12-04-26 23:50 | Claude (Claude Code) | Step 5.2 names the Kind column (v0.392.2). |
| 0.1 | 12-04-26 19:14 | Claude (Claude Code) | First draft, on the trainee's own chapter with their own administrator sign-in (Doug's choice B, 12-04-26). |
