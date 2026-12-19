# Release notes

Last Updated: 12-18-26 23:43 · Revision 0.3

This folder holds the weekly release notes of the applications in this repository, and is the source of every note published (plan `prds/132-release-notes-plan.md`, rulings RN1 to RN7). Each week has two notes. Nobody is sent a note: each is read in Help, under Release notes (RN1).

- The executive note is for every member of a chapter (RN2). Each item says whom it concerns: a mentor, staff, the chapter's administrator or the chapter leader. It names no outside product and gives version numbers only in its closing line.
- The technical note is for the members of the System Management Team and the customer relationship management (CRM) administrators (RN2, RN3).

## Files

- `2026-11-30-to-12-06-executive.md` and `2026-11-30-to-12-06-technical.md`: Monday 11-30-26 through Sunday 12-06-26, versions v0.364.2 to v0.402.1 (76).
- `2026-12-07-to-12-13-executive.md` and `2026-12-07-to-12-13-technical.md`: Monday 12-07-26 through Sunday 12-13-26, versions v0.403.0 to v0.471.0 (119).
- `2026-12-14-to-12-20-executive.md` and `2026-12-14-to-12-20-technical.md`: Monday 12-14-26 through Sunday 12-20-26; a draft, revision 0.1, written 12-18-26 to v0.503.8 (47 versions so far), redrafted on Monday 12-21-26.

A file is named `YYYY-MM-DD-to-MM-DD-executive.md` or `…-technical.md` by the week's Monday and Sunday. The publishing script reads the week and the kind from the name.

## The week boundary rule

A week runs from Monday through Sunday night's deployment. A Sunday night working session that runs past midnight belongs to the week it ends, when the commit times show one continuous session (no gap longer than about three hours). Otherwise a version is placed by the date `CHANGELOG.md` gives it.

- The night of 12-06-26: the session ran from 14:39 on Sunday to 02:01 on Monday 12-07-26; its last commit is `c63f4d91`. The next commit is at 11:02 that morning. So v0.402.0, v0.402.1 and that night's server work (agent 1.4.1, the hardening of Boston's and the Association's servers) are in the week of 11-30-26, and the week of 12-07-26 starts at v0.403.0.
- The night of 12-13-26: every version up to and including v0.471.0 (published 12-14-26 01:59 local) is in the week of 12-07-26, and anything published later is the following week's.

## The Monday routine

Each Monday the coordinator drafts the two notes of the week that ended with Sunday night's deployment (RN5, RN7).

1. Place the week's versions by the boundary rule above: read the commit times of Sunday night's session on `origin/main`, then `CHANGELOG.md`'s entries from the first version after the previous week's last one.
2. Read the public `/healthz` of Cleveland's production, the Association, Boston, Finger Lakes and `bma-central` for each one's version and `releaseTag`, and the tags and the history of `release-tag.txt` for any release cut to the chapters. Never sign in for a note; a fact that needs a sign-in stays "not recorded", and the note says which read would settle it.
3. Write both notes from the changelog, `OPEN-ITEMS.md` (searched by item number, never read whole) and those reads, at revision 0.1, each with its Last Updated line and change log. The executive note is written for every member; the technical note for the System Management Team and the CRM administrators.
4. Finish the previous week's draft if the week was drafted before it ended.
5. Put both notes on Doug's Your list for review. Nothing is published without his yes (RN5).
6. On his yes, publish both: first to the Association's central system, where Doug reads them in Help, then to the production central system `bma-central`, with the publishing script below.

Until the Help section is live (plan tasks 1 to 3), the notes wait here. At go-live every week from 11-30-26 is reviewed and published together (RN7).

## The publishing script

`scripts/publish_release_notes.py` (plan task 2; not yet built) compares this folder with a central system and lists each note as new, changed or the same. It is a dry run by default and exits non-zero on a difference; `--publish <file>` sends one note: its week, kind, title, revision and Markdown, taken from the file's name and text. Its key is the central system's publishing key, read from `~/.config/cbm-central/publish.env` and never printed. A correction is an edit to the file and a second publish; it replaces the published note and keeps its first publication time. The note's change log is not shown in Help.

## How the notes were produced

Written by Claude (Claude Code) on 12-14-26 from the repository at v0.471.0: every `CHANGELOG.md` entry of the two weeks, the commit history of `origin/main` for the period, the tags and the history of `release-tag.txt` for the releases cut to the chapters, `OPEN-ITEMS.md`, the root `CLAUDE.md`, the change log of `UI-STANDARDS.md`, and the plans and CRM handoff files the changelog names. No live system was read by the writer; the week of 12-07-26 also states what the coordinator session recorded from the live systems on the night of 12-13-26, marked as such. The repository's older files call the Finger Lakes chapter Lakeside. Where the repository does not say something, the notes say "not recorded"; a conclusion drawn from the repository is marked "inferred". On 12-18-26 the two weeks were brought into line with RN2 and the public `/healthz` of each system was read; the week of 12-14-26 was drafted from `CHANGELOG.md` v0.472.0 to v0.503.8 and the same reads.

A note on version numbers: several commit subjects carry a version that differs from the changelog's, because parallel sessions renumbered after a rebase (for example a commit subject says v0.413.0 for *Add a member*, which the changelog records as v0.423.0, and v0.461.1 for the fix the changelog records as v0.462.1). The notes follow the changelog. The changelog has no entries numbered 0.399.0, 0.464.0 or 0.465.0.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.3 | 12-18-26 23:43 | Claude (Claude Code) | Readers per rulings RN2 and RN3; the week of 12-14-26 drafted; the file names, the Monday routine and the publishing script described (plan 132, task 4) |
| 0.2 | 12-14-26 02:22 | Claude (Claude Code) | One boundary rule for both weeks, with where the line fell on the night of 12-06-26; version ranges and counts corrected; the coordinator's records and the Finger Lakes name noted |
| 0.1 | 12-14-26 02:16 | Claude (Claude Code) | First draft: the folder's contents, the week boundary rule and how the notes were produced |
