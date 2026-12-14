# My Profile — one profile page for every member

Last Updated: 12-13-26 22:53 · Revision 1.0 — see change log at the end.

One page where every signed-in member reads and changes what the chapter knows about them. It replaces the page named My Mentor Profile, which only the Mentor Team could open, and it takes over the name, phone and photo that My Settings edited. Ruled by Doug on 12-13-26, between 22:06 and 22:13, and built the same day. Operating mode: DETAIL.

## 1. Rulings (Doug, 12-13-26)

- **MP1 — One page, named My Profile.** Every signed-in member has it. The name My Mentor Profile is retired wherever a member reads it: the page's title and headings, the header, guides, courses and messages. The page's address stays `/mentorprofile/`, and the package and route keep their names, as `assignments` did, so saved links and the named browser tab keep working.
- **MP2 — What a member sees follows their mentor profile's type.** Every member sees the sections about the person: Contact information, Personal details, Personal interests and the photo. A member whose type is Mentor also sees the mentoring sections (Mentoring preferences, More about you, Public profile) and the live preview of the public website page. A blank type counts as Mentor, through `core/member_kinds.py` and no second rule. A member whose type is Member sees no mentoring section and no preview; the server refuses a mentoring field in their save, because the whitelist follows the type; and nothing a Member cannot see is required of them.
- **MP3 — Personal interests keeps its name and its place.** It stays in `CMentorProfile.description`. No CRM change.
- **MP4 — One edit place.** My Settings no longer edits name, phone or photo. Its *My details* panel is a short panel with a real link to My Profile, opened the way the member's menu opens it. This replaces ruling MS2 of `prds/member-settings-plan.md`.
- **MP5 — A sign-in with no member record still gets My Profile.** A sign-in with no mentor profile, such as a staff account, sees the sections stored on its Contact record, Contact information and Personal details, and no Personal interests box. It sees no error and no "contact staff" dead end. Everything stays "always me": no record id is ever taken from the page.
- **MP6 — The page says which fields fellow members can see.** Beside Birthday, Spouse name, Personal interests and every other field the directory's member profile page shows, in plain words, in a line that sits with the field and never under a panel's title.
- **MP7 — Opened from the menu under the member's name.** *My Profile* sits above *My Settings*, for every signed-in member, on both header code paths and on every application's shared header. It is removed from the home page's row of applications at every width and from every drop-down there. No team gate keeps a member out of their own profile.

## 2. How it was built

Routine choices, each the smallest that fits the rulings and `UI-STANDARDS.md`. Doug corrects any of them.

- **Three kinds of member, decided on the server** (`mentorprofile/service.py`): *mentor*, *member* and *sign-in*. `fields_for(kind)` is the one list that is both what the page shows and what a save may write. The page is told the kind and its fields; it never decides either.
- **Years of experience stays with Personal details for a mentor and a member.** It describes the person's career, and the directory shows it for both. A sign-in with no member record has nowhere to keep it.
- **LinkedIn profile URL stays in Public profile**, so only a mentor edits it. Ruling MP2 names that group as a mentoring section. The directory shows a member's LinkedIn address when the Contact has one; moving the field is Doug's call.
- **A sign-in with no member record (MP5).** Its Contact is the one its own User record links (`cLinkedContact`, written by User Administration's check); it is never looked for by name or email. That link is derived through a mentor profile today, so most sign-ins with no mentor profile have no linked Contact. For those the page shows the sign-in's own first name, last name and phone, which is what My Settings edited until MP4, so no member loses a way to change them.
- **The photo.** A mentor's and a member's photo is the mentor profile's (`profilePhoto`). It cannot be stored without a mentor profile, so a sign-in with no member record gets its sign-in's own picture (the User record's avatar), the picture My Settings edited.
- **CRM access.** A mentor's and a member's saves run as the member, with the existing heal of their own Contact's assignment, whose proof is the mentor profile. A sign-in with no member record is never stamped or escalated: its only proof of "own Contact" is a link on its own User record, which the member's role may be able to change. Its saves run as itself, and a refusal names the missing grant.
- **The lines of MP6** are a `seen` value on the field in the one field spec, drawn under the field. A test compares the marked fields with what the directory's member page reads. A sign-in with no member record has no directory page, so its fields carry no line.
- **`MENTOR_PROFILE_ALLOWED_TEAMS` is retired.** With no gate left to decide, it was removed from the settings and from System Settings. A deployment that still sets the variable is unaffected.
- **The first portal** (the home page with `HOME_V2` off) has no menu under the member's name, so it shows My Profile as a tile after the applications.
- **The action log** keeps the value *My Mentor Profile* for this page: the `app` field is a list in the CRM, and a value outside it is refused. Renaming it is a CRM change.
- **The page keeps its form on the page**, as a settings page does (`UI-STANDARDS.md` UI-10). It is not yet a View screen with an Edit pop-up (UI-25, UI-28).

## 3. Owed

- **CRM grants, to be read on each CRM before the page is offered to members who are not mentors.** A member typed Member needs what the Mentor Role gives a mentor: read and edit of their own mentor profile and their own Contact, and create on Attachment for the photo. A sign-in with no member record and a linked Contact needs edit on that Contact. A sign-in with no Contact needs User edit *own* (the Association's Mentor Role, Client Assignment Role and Mentor Administration Role give it; a role that leaves it unset allows it without strict access mode, as read 12-04-26).
- **Mentor Administration's completeness check** treats a Member as a mentor: a Member's record reads Incomplete until ethics agreement, training completed and terms accepted are ticked. None of the three is a My Profile field, so the page asks nothing of a Member. Whether a Member should need them is Doug's to rule.
- **The action log's value** for this page, a CRM list change, if staff should read *My Profile* in History.
- **Published twin.** `training/training-guide.md` now says My Profile and differs from its copy on the documentation site until Doug publishes it.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-13-26 22:53 | Claude (Claude Code) | Written from Doug's rulings MP1 to MP7 of 12-13-26 and built the same day on branch `feat/my-profile`. |
