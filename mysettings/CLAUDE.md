# mysettings/ — My settings

Last Updated: 01-01-27 12:10 · Revision 1.4

Every signed-in member's own settings page (`/mysettings/`). Plan and
rulings MS1 to MS7: `prds/member-settings-plan.md`. Member guide:
`my-settings.md`. Dark behind `MEMBER_SETTINGS`, read per request; what is
owed is in `OPEN-ITEMS.md` #99. Claude Code loads this file only when a
session works in this folder.

- **No team gate.** Everything on the page is the member's own.
  `router._require_member` is the gate; off answers 404, and the page shell
  in `core/app.py` does the same.
- **Every setting is saved by the endpoint that owns it, never a copy**:
  text size, the digest and the home page through
  `/api/portal/preferences`, *Remind me again* through
  `POST /api/courses/{id}/remind`. Nothing is stored by this package.
- **Name, phone and photo are not edited here.** Ruling MS2 was replaced
  on 12-13-26 by ruling MP4 of `prds/my-profile-plan.md`: My Profile
  (`/mentorprofile/`) is the one edit place for every signed-in member. The
  *My details* panel is a plain link to it, and the details endpoints are
  removed; never add a second edit place here. The save of a sign-in's own
  name, phone and picture lives in `mentorprofile/service.py`, where the CRM
  still decides who may edit their own sign-in (`App/user`'s
  `acl.table.User.edit`, read each time, never recomputed from roles).
- **Passwords**: changed through the CRM's own `PUT UserSecurity/password`
  as the member; never logged, stored or echoed. The request model has no
  length rules on purpose (FastAPI's 422 returns the input); lengths are
  checked in the endpoint. The CRM's refusals are mapped to words in
  `REFUSALS`. A change removes no sign-in token (EspoCRM 9.3.10 source;
  confirmed at stop 2).
- **The reset link** reuses `assignments.auth.request_password_reset`; a
  CRM that answers late is said to lack its mail server, not to be down.
  **With `APP_PASSWORD_MAIL` on it is the application's own link**
  (`passwords.service.send_link`, as the provisioning administrator, the
  member's own account only; `prds/crm-email-elimination-plan.md`).
- **Text size leaves the name menu while the switch is on** (Doug, after
  stop 1): `portal/frontend/home.js`.
- **The Home page panel is where a hidden home page panel is shown again**
  (Doug, 12-13-26; `UI-STANDARDS.md` UI-38): one tick per panel, written to
  the home page's own preference, `home.sections`, after reading it again so
  a collapse made meanwhile is kept. `/mysettings/api/me` names the member's
  panels by key (`portal.router._home_sections`); their titles are the home
  page's own list, `CBMHome.panels()`, which is why the page loads
  `/portal/home.js`. Never a second list of titles. Chapter News and
  Analytics are listed only where the home page shows them, asked the way
  the home page asks.
- **The Google Calendar panel** (#178, ruling CW1) is one switch, saved in
  the preference `calendar.reminders` (`{"on": false}` is off, absent means
  on). It is drawn only where the member's calendar would be read
  (`portal.calendar_meetings.applies`) and there is a database; `/me` sends
  the number of days as `sections.calendarDays`. All its words are
  `CALENDAR_WORDS` in `app.js`; what they promise is kept by
  `portal/calendar_meetings.py`.
- **Out of scope by ruling**: two-step verification (MS4, #98), time zone
  (MS6), themes (MS3), the CRM's own notifications (MS7).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.4 | 01-01-27 12:10 | Claude (Claude Code, helper 178) | The Google Calendar panel (#178, task 3). |
| 1.3 | 12-13-26 22:53 | Claude (Claude Code) | MS2 replaced by MP4 (Doug, 12-13-26): My details is a link to My Profile; the details endpoints are removed. |
| 1.2 | 12-13-26 22:04 | Claude (Claude Code) | The Home page panel lists the member's home page panels, each with a tick for shown (Doug, 12-13-26). |
| 1.1 | 12-07-26 23:17 | Claude (Claude Code) | The reset link is the application's own with `APP_PASSWORD_MAIL` on. |
| 1.0 | 12-04-26 01:23 | Claude (Claude Code) | Created with phase 4, after stops 1 to 3 passed. |
