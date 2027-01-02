# CLAUDE.md — My Profile (`mentorprofile/`)

Last Updated: 12-20-26 05:37 · Revision 0.2 — change log at the end.

Loaded when a session works in this folder. The root `CLAUDE.md` keeps the rules other packages rely on; `UI-STANDARDS.md` keeps every user interface rule. This page is My Profile's detail.

## My Profile (was My Mentor Profile) — `/mentorprofile`

One page for every signed-in member (v0.470.0; `prds/my-profile-plan.md`,
rulings MP1 to MP7), **with no team gate**, opened from the menu under the
member's name above My Settings — never from the row of applications. **Its
sections follow the member's own record, decided on the server through
`core/member_kinds.py`**: a mentor sees every section and the website
preview; a member typed Member sees Contact information, Personal details,
Personal interests and the photo, and a mentoring field in their save is
dropped; a sign-in with no member record edits what its own Contact or
sign-in holds. A field fellow members can see says so under the field. A
mentor edits their OWN
profile + linked Contact, with a live preview that is an **exact reproduction of
the public website mentor page** — the Elementor HTML and CSS were copied
verbatim from the live site into `mentorprofile/frontend/`. **Keep the marked
block in styles.css in sync if the website template changes.** Rendered at the
site's 1200px desktop width and scaled to fit; the mobile media block is
deliberately omitted.

- **The shared preview** (`MENTOR_PREVIEW_SHARED`, off by default; on at the
  Association since 11-16-26, never planned for Cleveland's production for
  now): the preview is drawn by the chapter website's own mentor profile,
  `website/content.profile_html`, from the mentor's unsaved values
  (`POST /mentorprofile/api/preview`). That function is the ONE drawing of a
  mentor profile — change the website profile there, never in a copy
  (decision 4.5 of `prds/chapter-website-plan.md`, answered B 11-16-26).
- **Always "me"** — no record id from the client. Every endpoint resolves the
  caller's own profile server-side via `resolve_manager_profile`.
- **A member whose role refuses `CMentorProfile` still gets their own** (#125):
  `service.OwnProfileClient` runs every call as the member and makes a refused
  (403) `CMentorProfile` list, read, save or photo call again under the
  organization-wide key; Contact and User calls never are. A member with the
  grant stays the CRM's modifier; for one without it the CRM names the key.
- **`PROFILE_FIELDS`** is the layout + whitelist and is deliberately
  **non-administrative**: status/type, compliance, dues, cbmEmail and departure
  are NOT in it, and smuggled changes are dropped. The page has no width cap.
  **Client Preferences** (`CMentorProfile.clientPreferences`) is written
  here and read only by the Client Administration team: never on the
  website, its preview, the member profile page or the Directories.
- Photo upload is base64 JSON → Attachment → `profilePhotoId`; display proxies
  through the app (`GET /photo`) because the browser can't reach the CRM.
- **Every photo loses its hidden details** (GPS position, camera, time; #88):
  `core/photo_metadata.py` cleans it when it is uploaded and again when it is
  served, on every road, and a file it cannot read is refused or shown as no
  photo. A new road that serves a picture calls `photo_metadata.download`,
  never `download_attachment`.
- Also hosts the **email-signature editor** (EspoCRM `Preferences.signature`),
  whose toolbar carries the Insert-logo button (`ORGANIZATION_LOGO_URL` — see
  the CBMRichText convention); uploaded/pasted images stay refused because
  recipients can't reach them.
- The `description` field is surfaced here as **"Personal interests"** — it is
  what the directory's mentor profile page shows to fellow members, and this is
  the single edit surface for it.
- The page-slot ↔ CRM-field mapping for the WordPress feed is in
  `cmentorprofile-summary-field.md`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-20-26 05:37 | Claude (Claude Code, helper 125-my-profile) | The rule for a member whose role refuses `CMentorProfile` (#125, option A). |
| 0.1 | 12-15-26 00:37 | Claude (Claude Code) | Moved verbatim from the root `CLAUDE.md` (open item 133, Doug's choice of option A, 12-15-26), which had passed its limit of 80,000 characters. |
