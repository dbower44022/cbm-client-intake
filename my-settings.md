# My settings — user guide

Last Updated: 01-01-27 16:26 · Revision 0.6 (draft for Doug's review) — see change log at the end.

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

Your name, phone, photo and other personal details are kept in **My
Profile**, the one place they are changed. Click **Open My Profile**, or
choose **My Profile** in the menu under your name.

### Notifications

- **Chapter News**: tick or untick *Email me a weekly digest of unread
  news*. Shown only while the weekly digest is switched on.
- **Training reminders you turned off**: each course whose reminder you
  stopped is listed, with *Don't remind me again* or with the **×** on its
  row in the home page's Reminders. Click **Remind me again** to bring its
  reminder back.

### Google Calendar

Only some chapters have this section. If you do not see **Google Calendar** in My settings, your calendar is not read for reminders: your chapter has not switched it on, or you cannot open Client, Partner or Funder Management. The rest of this section is for members who see it.

Your home page can remind you of a meeting you typed into Google Calendar and have not recorded as a session. The reminder is marked **Calendar** in the **Reminders** panel, and it says that the meeting is in your Google Calendar.

**What is looked at.** Your own main Google Calendar, for the next 14 days. Your chapter can choose another number of days. Each time, the application looks for a meeting with one of your clients, partners or funders: a guest who is one of their contacts, or a title that holds the company's name or a contact's first and last name.

**What is not kept.** An entry that matches none of your clients, partners or funders is not stored, and nobody sees it. An entry that does match is remembered for ten minutes at most, so that your home page opens quickly. Only you see these reminders. An entry's title is saved only when you save the meeting as a session.

**How to stop it.** Untick **Remind me of meetings in my Google Calendar that have no session.** The page says *Saved. Your Google Calendar will not be looked at.* From then on your calendar is not opened for these reminders. Sessions you already saved stay as they are. Tick the box to start again.

The time picker on a session's form still shades the times you are busy, and a session's invitation is still placed in your calendar. This choice does not change either of them.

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
- **A member's own details** are changed in My Profile, not here. A
  sign-in with no member record and no Contact changes its own name, phone
  and picture there, when the CRM allows it: a role's *User* permission,
  *edit*, read each time. To stop a team renaming its own sign-ins, set that
  role's User edit to *no*.
- **What is recorded.** A password change writes an action log row under
  *My settings*. A password itself is never recorded.
- **Not in My settings, by ruling**: two-step verification (`OPEN-ITEMS.md`
  #98 — our sign-in cannot complete it, so do not turn it on for anyone who
  uses the applications), a time zone, a theme, and the CRM's own email
  notifications.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.6 | 01-01-27 16:26 | Claude (Claude Code, helper 178) | New section *Google Calendar*: what is looked at, what is not kept, how to stop it (#178, ruling CW1). Draft for Doug's review. |
| 0.5 | 12-29-26 13:26 | Claude (Claude Code, helper 164-reminder-guides) | Training reminders you turned off also lists a course dismissed from the home page's Reminders (#164, ruling DR16). |
| 0.4 | 12-13-26 22:52 | Claude (Claude Code) | My details is a link to My Profile, the one place a member's name, phone and photo are changed (Doug, 12-13-26; `prds/my-profile-plan.md`, MP4). |
| 0.3 | 12-13-26 22:04 | Claude (Claude Code) | Home page: the list of panels with a tick for shown (Doug, 12-13-26). |
| 0.2 | 12-08-26 02:09 | Claude (Claude Code) | *More settings in the CRM* removed with its button, and the password line no longer says "and in the CRM": users never sign in to the CRM (Doug, 12-08-26; `OPEN-ITEMS.md` #110). |
| 0.1 | 12-04-26 01:23 | Claude (Claude Code) | First version, with phases 1 to 3 (v0.378.0 to v0.381.0). Draft for Doug's review; to be published to the docs site with his OK. |
