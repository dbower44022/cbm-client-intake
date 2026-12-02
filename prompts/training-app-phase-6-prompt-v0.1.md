# Kickoff prompt — the training application, phase 6: documentation

Last Updated: 12-02-26 12:16 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-02-26.** Start a fresh Claude Code
session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read
this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). This session writes
phase 6 of `prds/training-app-plan.md`, the last phase of the arc: the
documentation. Its stopping points are **stop 6a**, after the outline of the
staff guide and before any of it is written, and **stop 6**, at the end:
Doug's review. Between them, work proceeds without asking, except for a
decision that passes the two-part test.

The first reply states the operating mode and the `CLAUDE.md` files loaded.
Open every reply with the local time from `date`. Raise `OPEN-ITEMS.md` #87
(the Association's baseline re-capture) at the start; phases 4 and 5 added
to its list.

**Other sessions work in this checkout.** Commit only this session's files,
staged and committed in one step, then audit with `git show --stat`. Check
`pyproject.toml` on `main` for the next free version before bumping it. Do
not push unless Doug asks.

## Read first

- `prds/training-app-plan.md` whole, rulings TR1 to TR12 and § 5 above all:
  what the documentation describes.
- `training/CLAUDE.md`, especially *Courses served by the application*.
- The `courses/` package as phases 1 to 5 built it, `courses/catalog.py`'s
  docstring first (the `course.yaml` format, `guides:` and `onboarding:`
  included), and `courses/helpagent.py`'s.
- `CHANGELOG.md` v0.362.0 to v0.366.9, for what each phase shipped and what
  each stop found.
- An existing staff guide for its shape and register: `business-evaluation-guide.md`
  and `ambassador-program.md`.
- `scripts/publish_docs.py`, for how a guide reaches the documentation site
  (public: no credential and no live `@cbmentors.org` address).

## What phase 6 writes

1. **`training/CLAUDE.md`**: the course format (`course.yaml`, every key;
   the Markdown's step, checkpoint and revision rules; the tokens
   `{{training_url}}` and `{{signin:<role>}}`), the training system now
   being the Business Mentors Association's, how help reads a course and
   what a course writer does for it (`guides:`, steps a stranger can
   follow), and the two test courses to hide outside the Association.
2. **A staff guide**, `training-courses.md` at the repository root, in two
   parts: for members (the Training button, the reminder, a course page,
   *I need help* and what is kept), and for the report team (the training
   report, the CSV download, the help questions by step, and what to do
   when a step gathers questions). Plus System Settings for an
   administrator: the switches, the sign-ins, hiding a course, help's
   budget and its read-only sign-in, with a pointer to
   `training-help-api-user-crm-handoff.md`.
3. **Retiring the evaluation demo's Claude page** (TR7, decision 4): where
   Training courses is on, the course page replaces it. Decide at stop 6a
   whether the page is deleted, or kept with a notice for deployments where
   the switch is off, and update every place that links to it
   (`training/evaluation-staff-course/evaluation-demo.md`'s Status line,
   `OPEN-ITEMS.md` #92, `training/CLAUDE.md`).
4. The plan marked done, `OPEN-ITEMS.md` #92 cut to what is still owed, the
   root `CLAUDE.md`'s documentation table given the new guide, a changelog
   entry and a version bump.

## Stop 6a

Before writing the guide, hand Doug its outline (headings, and one line on
what each says), the decision on the evaluation demo's Claude page, and
whether the guide is published to the documentation site now or after his
review. Wait for his approval.

## Stop 6

Commit, then hand Doug the guide and `training/CLAUDE.md` for review, with
a short list of what changed elsewhere. Do not publish to the documentation
site until he approves. Wait for his result before closing the arc.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-02-26 12:16 | Doug | Approved as written. |
| 0.1 | 12-02-26 12:17 | Claude (Claude Code) | Drafted after stop 5 passed (12-02-26). |
