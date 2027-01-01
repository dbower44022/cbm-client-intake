# User Administration — administrator guide

Last Updated: 01-01-27 13:06 · Revision 0.7 — change log at the end.

**For:** the chapter's CRM administrators. Nobody else can open the page. **Status:** draft, for Doug's review before it is published to the documentation site. Design record and rulings: `prds/user-administration-plan.md` (U1 to U7).

User Administration is a page in the staff applications, at `/users/`. It does what the CRM's own Users screen does, except making an account (§ 5) — edit, deactivate and examine the accounts people sign in with — and adds what the CRM cannot know: the mentor profile, Contact, Google Workspace mailbox and Drive folders behind each account, what each account may do in plain words, a list of accounts with standing problems, and the link from each person's account to their own Contact.

**Every change is made with your own sign-in**, so the CRM's own rules apply and its history names you. Every change is also recorded in the application's action history with its old and new values; the History tab and the Activity page show it.

---

## 1. Switching it on

On **System Settings** (`/setup`), Settings tab, under **Platform → User Administration**, there are three switches. Each is read at once; nothing needs a restart.

- **User Administration** (`USER_ADMIN`) — the page itself. Off, the page answers *Not found*.
- **User Administration — link each login to its Contact** (`USER_CONTACT_LINK`) — see § 7.
- **User Administration — copy the Contact's name and phone to its login** (`USER_CONTACT_COPY`) — see § 7. Needs the one above.

The nightly linking and copying runs in the worker and needs the **administrator sign-in** (the provisioning account, *ESPO_PROVISION_USERNAME* and *_PASSWORD*). Enter it on System Settings so the worker has it too. The **Feature readiness** tab's card *Logins linked to their Contacts* says whether it is there.

## 2. Who can use it

Only a **CRM administrator**: an account whose Type is Administrator. Team membership does not matter. Anyone else who opens the page is told, in words, that it is for CRM administrators only. On the portal, the tile appears only to administrators.

## 3. The list

The list shows the accounts with the columns **Name, User name, Email, Status, Type, Teams**. It opens on the active accounts. One toolbar sits above it, as above every grid:

- **Filter** — opens a panel with the list's filters. **Status**: *Active* or *Inactive*. **Type**: tick any of *Regular*, *Administrator*, *Portal user* and *API user*. **Terms accepted**, *Yes* or *No*, while members accept the terms at sign-in; an account that is not a person, such as the one the application uses, is under *No*. The list follows each choice at once. **Show everything**, at the foot of the panel, lists the active and the inactive accounts together.
- **Clear** — returns to the active accounts, with an empty search.
- **The count** — for example "Filtered by: Status · 213 of 266 accounts".
- **Search** — matches the user name, the name, the email address, the title or the type.
- **Other Actions ▾** — *Account health* (§ 8) and *Logins and their Contacts* (§ 7); under a line, *Clear sort* and *Reset columns*.

The list has no pages: further accounts load as you scroll down. Your filters, sort and column widths are remembered for your next visit.

Click a row to open the account. Click a column heading to sort by it; drag a heading's edge to resize it.

## 4. One account

At the top: the name, its Type and its Status. At the right, **Edit** and **Other actions ▾**. Four tabs:

- **Details** — every field, arranged as the CRM's own screen arranges it. **Contact** names the person's own Contact (§ 7) or says why there is none, for example *Not a person's login* on an API account. **Terms accepted on**, while members accept the terms at sign-in, shows the day.
- **Permissions** — what the account may do, in words, record type by record type: read, edit, create, delete, and at what level (every record, their teams' records, their own, none). This is the CRM's own answer, the same as its Access dialog, with the role each permission comes from. **Compare with another account** shows a second account beside it, so you can see why one person can do something another cannot.
- **The person** — what the account is tied to in the chapter: its own Contact, its mentor profile (and whether the profile's CBM email matches the user name), its Google Workspace mailbox, its Drive folders, and any open login faults from the daily login check.
- **Preferences** — the account's own settings: the Locale box (such as time zone and date format) and, under General, the email signature. Each choice shows the value the CRM is actually using, whether the account's own or the CRM's default.

The page does not offer the CRM's *Log in as* another user (ruling U4). The Permissions tab is how you see what someone else sees.

## 5. Where accounts come from, and editing one

**User Administration does not make accounts.** No account is ever created by hand: not in an application screen, and not in the CRM.

- **A person's sign-in** is made by Mentor Administration's provisioning when they are approved after registering. Every member, mentoring or not, joins through the chapter's public registration form, where they accept the terms and are reviewed. Provisioning also makes the mailbox and links the sign-in to the mentor profile.
- **An account that is not a person**, such as an API user or a system account, is created only by a deployment script or an update script kept with the software, run with a dry run first. The script is the record of why the account exists. Ask the people who maintain the software; never make one in the CRM's own Users screen. It then appears in the list here, where it can be examined and edited.

**Edit** opens the form: name and sign-in, email addresses and phone numbers, type and active, teams (with each team's position and the default team), and roles. **Copy access from another account** fills the teams and roles from an account you pick, for you to adjust.

- **Only what you change is sent.** Save with nothing changed says *Nothing was changed*.
- **A login on a mentor profile keeps its user name**, which is the profile's CBM email; change the CBM email in Mentor Administration.
- **You cannot deactivate your own account or remove its Administrator type** here.
- **While copying is on (§ 7)**, a linked account's salutation, first name, last name and phone are shown as the Contact's, with an **Edit on the Contact** button, and cannot be changed in this form.
- **No password** is ever typed into, shown by or stored in the application (§ 6).

## 6. Other actions

Each action opens a pop-up that explains it, and runs only when you confirm.

- **Email a password-change link** — the CRM emails the person a link to choose a new password. Their current password keeps working until they do. The usual choice.
- **Email a new password** — the CRM makes a new password and emails it. The current one stops working at once.
- **Reset two-factor authentication** — for a person who lost their phone. The pop-up says whether it is on; when it is off there is nothing to reset. Not offered on a portal account, and refused for your own.
- **Generate a new API key** — on an API account only. The key is shown once, in the pop-up, with a Copy button; it is never stored or logged, and the old key stops working.
- **Deactivate** / **Activate** — an inactive account cannot sign in; its records and history stay. This is the normal way to end someone's access.
- **Delete** — only for an account that has never signed in and is assigned to no record. Otherwise the pop-up says why it cannot, and offers Deactivate (ruling U2).

The two email actions need the CRM's outgoing mail to work. Where it does not, the pop-up says the CRM could not send the email, in red.

## 7. Logins and their Contacts

Each person's account is linked to their own Contact, so the two can be kept in step (rulings U6 and U7).

**How the link is found.** From the account, to the one mentor profile it is on, to that profile's Contact. The link is never guessed: if the account is on two mentor profiles, if the profile's CBM email is not the user name, or if the account already points at a different Contact, nothing is written and the page says why. Accounts that are not a person's (API, system and portal accounts) have none.

**The page** (*Other Actions ▾ → Logins and their Contacts*; it opens on the logins that differ from their Contact, and **Filter** → **Show** offers the logins with no Contact or every login) lists every account with its Contact, or why it has none, and, for each linked account, where its salutation, first name, last name or phone differs from the Contact's. **Show** narrows it to the accounts that differ, those with no Contact, or every account. **Run the check now** links every account whose link is empty, at once.

**Copying.** With the copy switch on, **the Contact wins**: its salutation, first name, last name and primary phone are copied to the account — each night, when you click Run the check now, and at once when My Profile or Mentor Administration saves one of them. A change made to those four fields on the account itself, in the CRM's own screens, is put back to the Contact's value by the next check. **Email is never copied**: the account's email is the member's mailbox and sign-in name; the Contact's is their personal address. Each copy is recorded with the old value.

**Before switching copying on in a chapter**, read the list of accounts that differ, and fix the Contact wherever the account holds the better value: from then on, the Contact's value is the one that stays.

## 8. Account health

*Other Actions ▾ → Account health* lists standing problems with the accounts. Each section says its fix; click a name to open the account and fix it there. The report changes nothing.

- **Active regular accounts with no team** — they see almost nothing. Give them their team (Edit).
- **Administrator accounts** — every one, with its last sign-in. An administrator account nobody uses, or one a person does not need, is made Regular or deactivated.
- **Active accounts not signed in for 90 days** — ask the person; deactivate if no longer needed.
- **Active accounts of members who have left** — the mentor profile's status is Resigned, Retired, Terminated or Declined, or its departure date has passed. Deactivate.
- **Accounts never signed in, 14 days after they were made** — the person may never have had their sign-in. Email a password-change link, or deactivate.

Each row's **Kind** says who uses the account: *Person*; *Program: this application's provisioning sign-in* (the account the application uses to create logins, which must stay an active administrator); *The CRM's own first administrator* (`admin`, made when the CRM was installed); or *Not a person: no email address and no linked Contact*, such as the configuration administrator `crm.config`. A program's sign-in is not a person's account to clean up: leave it unless you know the program no longer needs it.

Only regular and administrator accounts are checked; API, system and portal accounts are left out. **Check again** reads everything afresh. A last sign-in the CRM could not report is shown as *Could not be read*, and such an account is never listed as never signed in.

## 9. Where changes are recorded

Every change made on this page — and every link and copy made by the nightly check — is recorded in the action history with the account, the person who made it, and each field's old and new value. Find it on the **Activity page** by person or date. The account's own CRM stream is left alone: it is what that person reads.

---

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.7 | 01-01-27 13:06 | Claude (Claude Code) | The filter and the day, *Terms accepted* (#177). |
| 0.6 | 12-14-26 02:20 | Claude (Claude Code) | § 3, § 7 and § 8 follow the grid standard (`UI-STANDARDS.md` UI-31): the toolbar, Filter with Status and Type in place of the Show list, the count, scrolling in place of pages, and the list's Other Actions ▾. |
| 0.5 | 12-14-26 01:30 | Claude (Claude Code) | **New account** is removed (Doug's ruling 12-14-26). § 5 now says where accounts come from: a person's sign-in from Mentor Administration's provisioning after they register and are approved, an account that is not a person only from a deployment or update script, never by hand in the CRM. § 3 and the introduction follow. Replaces 0.4's tick. |
| 0.4 | 12-14-26 00:50 | Claude (Claude Code) | § 5: a person's account is never made here; New account needs the tick *Not a person* for a Regular or Administrator account, and otherwise stops and names the registration form (Doug's decision 12-14-26). |
| 0.3 | 12-13-26 22:53 | Claude (Claude Code) | The page My Mentor Profile is named My Profile (Doug, 12-13-26; `prds/my-profile-plan.md`, MP1). Nothing else changed. |
| 0.2 | 12-04-26 23:50 | Claude (Claude Code) | § 8: the Kind column (v0.392.2). |
| 0.1 | 12-04-26 19:11 | Claude (Claude Code) | First draft (plan phase 5), covering phases 1 to 4 and 3a. For Doug's review before publishing. |
