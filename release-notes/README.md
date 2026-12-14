# Release notes

Last Updated: 12-14-26 02:22 · Revision 0.2

This folder holds the weekly release notes of the applications in this repository. Each week has two notes.

- The executive note is for chapter leaders, the people who run a chapter. It names no outside product and gives version numbers only in its closing line.
- The technical note is for the engineers and customer relationship management (CRM) administrators of the chapters.

## Files

- `2026-11-30-to-12-06-executive.md` and `2026-11-30-to-12-06-technical.md`: Monday 11-30-26 through Sunday 12-06-26, versions v0.364.2 to v0.402.1 (76).
- `2026-12-07-to-12-13-executive.md` and `2026-12-07-to-12-13-technical.md`: Monday 12-07-26 through Sunday 12-13-26, versions v0.403.0 to v0.471.0 (119).

## The week boundary rule

A week runs from Monday through Sunday night's deployment. A Sunday night working session that runs past midnight belongs to the week it ends, when the commit times show one continuous session (no gap longer than about three hours). Otherwise a version is placed by the date `CHANGELOG.md` gives it.

- The night of 12-06-26: the session ran from 14:39 on Sunday to 02:01 on Monday 12-07-26; its last commit is `c63f4d91`. The next commit is at 11:02 that morning. So v0.402.0, v0.402.1 and that night's server work (agent 1.4.1, the hardening of Boston's and the Association's servers) are in the week of 11-30-26, and the week of 12-07-26 starts at v0.403.0.
- The night of 12-13-26: every version up to and including v0.471.0 (published 12-14-26 01:59 local) is in the week of 12-07-26, and anything published later is the following week's.

## How the notes were produced

Written by Claude (Claude Code) on 12-14-26 from the repository at v0.471.0: every `CHANGELOG.md` entry of the two weeks, the commit history of `origin/main` for the period, the tags and the history of `release-tag.txt` for the releases cut to the chapters, `OPEN-ITEMS.md`, the root `CLAUDE.md`, the change log of `UI-STANDARDS.md`, and the plans and CRM handoff files the changelog names. No live system was read by the writer; the week of 12-07-26 also states what the coordinator session recorded from the live systems on the night of 12-13-26, marked as such. The repository's older files call the Finger Lakes chapter Lakeside. Where the repository does not say something, the notes say "not recorded"; a conclusion drawn from the repository is marked "inferred".

A note on version numbers: several commit subjects carry a version that differs from the changelog's, because parallel sessions renumbered after a rebase (for example a commit subject says v0.413.0 for *Add a member*, which the changelog records as v0.423.0, and v0.461.1 for the fix the changelog records as v0.462.1). The notes follow the changelog. The changelog has no entries numbered 0.399.0, 0.464.0 or 0.465.0.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-14-26 02:22 | Claude (Claude Code) | One boundary rule for both weeks, with where the line fell on the night of 12-06-26; version ranges and counts corrected; the coordinator's records and the Finger Lakes name noted |
| 0.1 | 12-14-26 02:16 | Claude (Claude Code) | First draft: the folder's contents, the week boundary rule and how the notes were produced |
