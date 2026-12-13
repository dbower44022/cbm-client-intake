# Kickoff prompt — the chapter CRMs' roles brought to the standard (#120)

Last Updated: 12-13-26 18:11 · Revision 1.0 — see change log at the end.

**Approved by Doug as written, 12-13-26.** Start a fresh Claude Code session rooted in `~/Dropbox/Projects/cbm-client-intake`, tell it to read this file, and tell it to follow everything below the line.

---

## Kickoff

**Operating mode: DETAIL** (this repository's default). Doug chose option A on 12-13-26: bring the three chapter CRMs (the Business Mentors Association, Boston, Lakeside) to the roles standard, group by group, **the API key's delete grant first**. The finding is `OPEN-ITEMS.md` #120.

**Stopping points.** Stop 1: the reads, the groups and the dry runs, before anything is written to any CRM. Stop 2: after the first group is applied on the Association's CRM. Stop 3: after the same group is applied on Boston and Lakeside. Each later group repeats stops 2 and 3. Between stops, work proceeds without asking, except for a decision that passes the two-part test. **Nothing is written to a CRM without Doug's go, in words, for that CRM and that group.**

The first reply states the operating mode and the `CLAUDE.md` files loaded. Open every reply with the local time from `date`.

**Other sessions work in this checkout.** Build on a branch in a worktree under `~/work`, never inside Dropbox. Commit only this session's files. Run the whole suite after the final rebase. Do not push; Doug pushes. Another session is building partner manager access (#111) and owns the two Own roles and the two manager teams: leave them out of every comparison and every write.

## Read first

- `OPEN-ITEMS.md` #120, and `prds/chapter-network/roles-standard/differences-2026-08-31.md` in full: the ruling (production is the standard), group A (the API key's delete, sanctioned on crm-test only), groups B and C.
- The memory on comparing roles against the standard: normalise first (missing actions are *no*, *not-set* equals *no*), compare dictionaries, never compare against an older snapshot of the same CRM.
- `scripts/align_crmtest_roles.py` (the worked example: idempotent, dry run by default, a hard refusal outside its one CRM), `scripts/capture_roles.py`, `scripts/rehearsal/apply_api_half.py` (how the chapters got their roles) and `scripts/run_with_admin.py` (`--env ~/.config/cbm-bma/bma.env`, `~/.config/cbm-boston/boston.env`, `~/.config/cbm-lakeside/lakeside.env`; parsed, never sourced).
- The root `CLAUDE.md` gotchas on roles: the API role needs Team read and Assignment Permission *all* together (the memory on roles standard conformance); a role naming a field or feature the CRM lacks is refused whole; effective access is the union of team-attached roles.

## Before planning: what the standard is today

The 08-31-26 capture predates every record type built since (Ambassador, Business Evaluation, Chapter News, outreach, survey responses and others). The ruling makes **production** the standard, so:

1. **Capture production's roles now**, read-only, with `scripts/capture_roles.py` in production's web container (the memory on DigitalOcean console scripting; ask Doug if it is refused). Save it beside the 08-31 capture, dated.
2. **Compare each chapter against that capture**, normalised, every role and every permission. A record type production lacks is not a difference to remove: list it separately as "chapter only".
3. **Check what the application deletes through the API key** before planning group A. Read every `client.delete` / `api_client.delete` on a CRM record in the code (one known: `campaigns/imports.py` deletes a lead, `CProspect`) and what production's API role grants for each. If production grants delete for a record type the code deletes, that grant is the standard and stays.

## The groups

Propose the groups at stop 1, from the comparison. The expected first group, as Doug chose:

- **Group 1, the API key's delete.** `CustomAppAPIRole` delete set to what production grants, record type by record type: *no* everywhere production says *no*.

Then, for Doug to order at stop 1: the Mentor Role's email records (`CCommunication`, `CConversation`) and its partner edit; the two `User` grants (Client Assignment Role, ClientMentorIntakeRole); the API role's Assignment Permission; the Report and Report Category entries (only where the add-on is installed now); anything else the comparison finds. For each group, say what a real user can do differently afterwards.

## What the session builds

1. **The script**, `scripts/align_chapter_roles.py`: reads the standard capture, compares, and for one named group writes only that group's cells. Dry run by default, `--apply` to write, `--group <name>` required. Idempotent; reads every changed role back; refuses to touch the two Own roles and the two manager teams of #111, and any role not in the standard.
2. **Tests** for the comparison (normalising, chapter-only record types, the excluded roles), the group selection and the idempotent second run.
3. **The dry runs** on the three CRMs, saved under `prds/chapter-network/roles-standard/`, with a short findings document there (`chapter-alignment-<date>.md`, with revision control and a change log).
4. `OPEN-ITEMS.md` #120 updated at each stop.

## Stop 1

Commit, then give Doug in the chat: what the comparison found (a short list per CRM), the proposed groups in order with what each changes for users, group 1's dry-run output, and one question: "Apply group 1 on the Business Mentors Association's CRM?" After his go, apply, read back, run the application's EspoCRM integration test on the Association if it exists, and stop (stop 2). Boston is a chapter's live system: its apply waits for its own go (stop 3).

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.0 | 12-13-26 18:11 | Doug | Approved as written. |
| 0.1 | 12-13-26 18:10 | Claude (Claude Code) | Drafted after Doug's option A, 12-13-26. |
