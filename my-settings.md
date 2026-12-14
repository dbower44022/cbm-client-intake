# My settings — user guide

Last Updated: 12-13-26 22:04 · Revision 0.3 (draft for Doug's review) — see change log at the end.

My settings is where any signed-in member changes their own choices in the
applications. Part 1 is for members. Part 2 is for administrators. The
design and Doug's rulings are in `prds/member-settings-plan.md`.

## Part 1 — for members

### Opening My settings

On the home page, click your name at the right end of the header bar, then
click **My settings**. It opens in its own tab. Every member can open it;
no team is needed.

### Text size

Choose **Standard**, **Large** or **Larger**. Every page of the
applications grows at once, and the choice follows you to any computer you
sign in on. While My settings is switched on, this is the only place to
choose it.

### Password

To change your password, type your current password, then the new one in
both boxes, and click **Change my password**. The line above the button
says what the CRM asks of a password, such as a number of characters or
digits. If the CRM refuses, the page says why and that nothing was
changed. You stay signed in after a change; use the new password the next
time you sign in.

If you have forgotten your current password, click **Email me a reset link
instead**. The CRM emails a link to your sign-in address; follow it to
choose a new password. If the CRM cannot send email, the page says so.

### My details

If you have a mentor profile, your name, phone and photo are kept in **My
Mentor Profile**, where clients, fellow members and the website read them.
My settings says so and offers a button that opens it.

Otherwise you can change your first name, last name, phone and picture
here, and click **Save my details**. Type the phone with its area code. If
the CRM does not let your sign-in change its own details, the boxes are
greyed and a sentence says to ask an administrator.

### Notifications

- **Chapter News**: tick or untick *Email me a weekly digest of unread
  news*. Shown only while the weekly digest is switched on.
- **Training reminders you turned off**: each course whose reminder you
  stopped with *Don't remind me again* is listed. Click **Remind me again**
  to bring its reminder back.

### Home page

**Panels shown on your home page** lists each panel of your home page with
a tick. Untick a panel to hide it; tick it to show it again. A panel you hid
with **Hide**, in its **Options** menu on the home page, is shown again here.

**Reset my home page** shows and opens every panel of your home page
again, including any you hid or collapsed.

### My access

Lists your teams and the applications and directories they open to you.
If an application you need is missing, ask an administrator to add you to
its team. A CRM administrator is told that every application is open.

## Part 2 — for administrators

- **The switch.** System Settings, Settings tab, *Staff and mentor tools*,
  **My settings** (`MEMBER_SETTINGS`). Off by default; off, the page and
  its link answer Not found, and the name menu keeps Text size.
- **Who may change their own details** is the CRM's decision, read each
  time from the member's own permissions: a role's *User* permission,
  *edit*. A role that leaves it unset allows it on a CRM that does not run
  strict access mode. To stop a team renaming its own sign-ins, set that
  role's User edit to *no*.
- **What is recorded.** A password change, a details change (old and new
  values) and a picture change each write an action log row under *My
  settings*. A password itself is never recorded.
- **Not in My settings, by ruling**: two-step verification (`OPEN-ITEMS.md`
  #98 — our sign-in cannot complete it, so do not turn it on for anyone who
  uses the applications), a time zone, a theme, and the CRM's own email
  notifications.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-13-26 22:04 | Claude (Claude Code) | Home page: the list of panels with a tick for shown (Doug, 12-13-26). |
| 0.2 | 12-08-26 02:09 | Claude (Claude Code) | *More settings in the CRM* removed with its button, and the password line no longer says "and in the CRM": users never sign in to the CRM (Doug, 12-08-26; `OPEN-ITEMS.md` #110). |
| 0.1 | 12-04-26 01:23 | Claude (Claude Code) | First version, with phases 1 to 3 (v0.378.0 to v0.381.0). Draft for Doug's review; to be published to the docs site with his OK. |
