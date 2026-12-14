# My settings — the member settings screen

Last Updated: 12-13-26 22:53 · Revision 1.0

A screen where any signed-in member changes their own settings and account
details. Requested by Doug 12-03-26. Operating mode: DETAIL. Nothing is built
until Doug approves this plan; approving it approves the stopping points in § 5.

## 1. Rulings (Doug, 12-03-26)

- **MS1 — Settings that matter here, plus the account basics (option B).**
  Every setting on the screen visibly changes something in these applications.
  The CRM's own screen preferences (dashboard layout, tab list, its theme, its
  page width) are not copied; one link reads "More settings in the CRM".
  **The link was removed 12-08-26 (v0.409.1)** under Doug's rule that users
  never sign in to the CRM (`OPEN-ITEMS.md` #110).
- **MS2 — Name, phone and photo have one edit place (option B).** A member
  with a mentor profile sees them read-only, with a link to My Mentor Profile,
  which already edits the Contact and the photo. A member without a mentor
  profile edits their CRM sign-in's own name, phone and picture here.
  **Replaced 12-13-26 by ruling MP4 of `prds/my-profile-plan.md`** (Doug):
  My Profile is the one edit place for every signed-in member, My settings'
  *My details* panel is a link to it, and the details endpoints are removed.
- **MS3 — No theme in the first release (option B).** Themes (light, dark,
  high contrast) are a later phase of their own: 49 stylesheets hold 1,923
  hard-coded colours that must become colour tokens first (counted 12-03-26).
- **MS4 — No two-step verification in this arc (option C).** Our sign-in
  cannot complete the CRM's second step; the risk is `OPEN-ITEMS.md` #98.
- **MS5 — Password: change in place, with the reset email beside it
  (option C).**
- **MS6 — No time zone setting (option A).** Screens keep the browser's clock.
- **MS7 — Notifications: only what the applications send (option A).** The
  Chapter News digest on or off, and the training reminders the member turned
  off, each with "Remind me again". The CRM's own email notifications are not
  offered.

## 2. Routine choices, announced

- **Where it opens:** *My settings* in the account menu under the member's
  name on the home page header bar, above Sign out. The page is `/mysettings/`
  (not `/settings/`, so it is never confused with System Settings at
  `/setup/`); the package is `mysettings/`.
- **Who:** every signed-in member. No team gate.
- **Switch:** `MEMBER_SETTINGS`, off by default, read per request; off answers
  404 as an unmounted page would. Checked on the Business Mentors
  Association's system first.
- **Text size moves out of the account menu while My settings is on**
  (Doug, 12-03-26, after stop 1; v0.378.2). Where My settings is off, the
  menu keeps it, so a member always has one place to choose it.
- **Reset my home page:** one button that clears `home.sections`, so a hidden
  section comes back.
- **My access, read only:** the teams the member is in, and the applications
  and directories open to them, by the portal's own rules
  (`portal.router._apps_for`), with the membership read fresh. Which team
  opens which application is not shown: that would be a second copy of the
  portal's gates. It answers "why can't I see X?" without a support call.
- **The password change is recorded** in the action log as "changed own
  password", never the password itself. Preference changes are not recorded.
- The page follows every project convention: `busy.js` first, `textsize.js`
  after it, `{{org}}` and `{{abbr}}` tokens, the shared panel style, buttons
  never disabled, no page-width cap.

## 3. What is verified

- **Password change in place exists** on both EspoCRM versions we run
  (9.3.10 at Cleveland, 10.0.10 at Boston and Lakeside): `PUT
  UserSecurity/password` with `password` and `currentPassword`, as the
  signed-in user. Read from EspoCRM's source at those two tags, 12-03-26.
- **The reset email** is the existing `POST /api/portal/forgot-password`.
- **The preference store** (`/api/portal/preferences/{key}`) is a whitelist
  in `portal/router.py`; `news.digest`, `home.sections` and `ui.textSize`
  are already in it.

## 4. What is not yet verified (checked at the start of the phase that needs it)

- Whether a password change ends the member's other CRM sessions, or the
  token in our own session cookie. **Read from EspoCRM 9.3.10's source,
  12-04-26: it does not** (nothing removes tokens on a password change);
  **Confirmed live at stop 2** (Doug, 12-04-26): the page stayed signed in
  after the change. Phase 2 checks it live; if the token dies,
  the member is signed in again with the new password, never sent to the
  sign-in screen with no explanation.
- Whether a member's own role lets them edit their CRM sign-in's name, phone
  and picture. Phase 3 checks it as a real non-administrator; if refused, the
  details become read-only with a message, not a new CRM grant.
  **Answered 12-04-26:** the page asks the CRM itself (`App/user`'s
  permissions) each time. Read on the Association's CRM as its
  administrator: the Mentor Role, Client Assignment Role and Mentor
  Administration Role give User edit *own*; the other roles leave it unset.
  A member with a mentor profile who cannot open My Mentor Profile (not in
  its team) edits the sign-in here. **Stop 3 (Doug, 12-04-26):** Mark
  Marketing, whose only role leaves the permission unset, was offered
  editable fields — so an unset permission allows it on the Association's
  CRM (it does not run the CRM's strict access mode).
- How the CRM's password rules (length, letters, digits) are read, so the
  screen can show them before the member types. **Answered from source,
  12-04-26:** the `passwordStrength*` Settings, which no administrator-only
  list holds, so a member's own `GET Settings` carries them.

## 5. Phases and stopping points

Each phase ends at a stop: Doug checks it on the Business Mentors
Association's system, and the next phase waits for his go-ahead.

1. **The page.** The switch, the account-menu link, the page frame, and the
   sections that use what already exists: Text size, Notifications (digest
   and "Remind me again"), Reset my home page, My access, and the link to the
   CRM's own settings. **Stop 1.**
2. **Password.** Change in place, the CRM's refusals in plain words, and
   "Email me a reset link instead". Checked live with a training sign-in.
   **Stop 2.**
3. **My details.** Read-only with a link for a member with a mentor profile;
   editable name, phone and picture for one without. Checked as a real
   non-administrator of each kind. **Stop 3.**
4. **Documentation.** A member guide, `mysettings/CLAUDE.md`, the
   `CHANGELOG.md` entries, and a line in the root `CLAUDE.md`. **Stop 4.**

## 6. Later, by ruling

- Themes (MS3), after the colour-token conversion.
- Two-step verification (MS4, `OPEN-ITEMS.md` #98).
- The CRM's own email notifications, if members report unwanted CRM emails
  (MS7).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-13-26 22:53 | Claude (Claude Code) | MS2 replaced by ruling MP4 of `prds/my-profile-plan.md` (Doug, 12-13-26): My settings no longer edits name, phone or photo. |
| 0.9 | 12-08-26 02:10 | Claude (Claude Code) | MS1: the "More settings in the CRM" link removed (v0.409.1; Doug's rule 12-08-26, #110). |
| 0.8 | 12-04-26 01:23 | Claude (Claude Code) | Phase 4 written: `my-settings.md` (draft 0.1), `mysettings/CLAUDE.md`, the root `CLAUDE.md` entry, `OPEN-ITEMS.md` #99. Stop 4, Doug's review of the guide, is owed; Doug closed the session. |
| 0.7 | 12-04-26 01:13 | Claude (Claude Code) | Stop 3 passed on the Association's system (Doug): Joe Mentor sent to My Mentor Profile, Mentor Admin's details changed and put back, Mark Marketing offered editable fields. |
| 0.6 | 12-04-26 00:56 | Claude (Claude Code) | Phase 3 built as v0.381.0. § 4's second check answered. |
| 0.5 | 12-04-26 00:43 | Claude (Claude Code) | Stop 2 passed on the Association's system (Doug): refusals, a change and back, still signed in after it, the reset link. |
| 0.4 | 12-04-26 00:15 | Claude (Claude Code) | Phase 2 built as v0.380.0. § 4: the first and third checks answered from EspoCRM's source (no token removal on a password change; the rules are member-readable Settings); the live check is stop 2. |
| 0.3 | 12-03-26 23:50 | Claude (Claude Code) | Stop 1 passed (Doug). Text size leaves the account menu while My settings is on (v0.378.2). |
| 0.2 | 12-03-26 23:21 | Claude (Claude Code) | Approved by Doug (option 1). Phase 1 built as v0.378.0: the page is `/mysettings/`; My access lists what is open to the member rather than which team opens each. |
| 0.1 | 12-03-26 23:04 | Claude (Claude Code) | Drafted from Doug's rulings MS1 to MS7 of 12-03-26. |
