# Release notes

Last Updated: 12-14-26 02:16 · Revision 0.1

This folder holds the weekly release notes of the applications in this repository. Each week has two notes.

- The executive note is for chapter leaders, the people who run a chapter. It names no outside product and gives version numbers only in its closing line.
- The technical note is for the engineers and customer relationship management (CRM) administrators of the chapters.

## Files

- `2026-11-30-to-12-06-executive.md` and `2026-11-30-to-12-06-technical.md`: Monday 11-30-26 through Sunday 12-06-26, versions v0.364.2 to v0.401.2.
- `2026-12-07-to-12-13-executive.md` and `2026-12-07-to-12-13-technical.md`: Monday 12-07-26 through Sunday 12-13-26, versions v0.402.0 to v0.471.0.

## The week boundary rule

A week runs from Monday through Sunday night's deployment. A version is placed by the date `CHANGELOG.md` gives it. The week of 12-07-26 also takes the whole of Sunday night's working session of 12-13-26, which ran past midnight: every version up to and including v0.471.0 (published 12-14-26 01:59 local) is in that week, and anything published later is the following week's. The Sunday night session of 12-06-26 also ran past midnight; its versions dated 12-07-26 (v0.402.0, v0.402.1) and its server work dated 12-07-26 are reported in the week of 12-07-26, by their date.

## How the notes were produced

Written by Claude (Claude Code) on 12-14-26 from the repository at v0.471.0: every `CHANGELOG.md` entry of the two weeks, the commit history of `origin/main` for the period, the tags and the history of `release-tag.txt` for the releases cut to the chapters, `OPEN-ITEMS.md`, the root `CLAUDE.md`, the change log of `UI-STANDARDS.md`, and the plans and CRM handoff files the changelog names. No live system was read. Where the repository does not say something, the notes say "not recorded"; a conclusion drawn from the repository is marked "inferred".

A note on version numbers: several commit subjects carry a version that differs from the changelog's, because parallel sessions renumbered after a rebase (for example a commit subject says v0.413.0 for *Add a member*, which the changelog records as v0.423.0, and v0.461.1 for the fix the changelog records as v0.462.1). The notes follow the changelog. The changelog has no entries numbered 0.399.0, 0.464.0 or 0.465.0.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-14-26 02:16 | Claude (Claude Code) | First draft: the folder's contents, the week boundary rule and how the notes were produced |
