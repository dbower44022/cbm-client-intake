# Kickoff — 144-tester-role: the test credential file and the sign-in script

Last Updated: 12-17-26 14:58 · Revision 0.1 — change log at the end.

## The problem, in Doug's words (12-17-26)

"Testing gets its own role and standard. … test passwords live in a credential file outside git that a sign-in script uses, so the tester signs in without Doug and no session ever reads the file."

## Facts already known

- `coordination/tester.md` 0.1 (draft) is written: the role, where testing happens, the test accounts (from `training/association-training-guide.md` 0.3 section 4 only), the daily test sitting. Read it first.
- Today a live check runs in Doug's own Chrome through the claude-in-chrome extension; Chrome holds one sign-in for all its tabs, so Doug signs in by hand for each account (topic 140's tests, 12-17-26, needed three hand sign-ins). Verified in this session.
- The applications' sign-in is `POST /api/portal/login` (`portal/`), which puts the CRM token in a signed session cookie (root `CLAUDE.md`, "Portal + authentication"). Read from the file, not tried by script.
- Training passwords are set by `scripts/sandbox/training_logins.py --set-passwords` at the keyboard and "kept in the password vault" (its header). Read 12-17-26.
- Existing credential files (`~/.config/cbm-bma/bma.env`) are read by scripts, never by a session; memory note "never read .env with a shell".
- `core/signin_guard.py` (`SIGNIN_GUARD`) covers a page when the browser's sign-in changes in another tab.

## What to analyse

1. How a browser used by a tester is signed in as a named test account without the password passing through a session: a script that logs in and hands the browser a session cookie; a separate browser profile per account; a headless browser the tester drives instead of Doug's Chrome; or another way. What each costs, and what the auto-mode classifier will allow.
2. Where the credential file lives, its format, who writes it (Doug alone, from his vault), and how it is kept out of git, Dropbox and every session's reading.
3. Whether the tester keeps using Doug's Chrome at all, and what that means for his own sign-ins there.
4. The test accounts the training guide does not name (administrator; a member with a real mailbox), and how the guide comes to name them.

## The deliverable

`prds/144-tester-role-plan.md`: the rulings, and a last section "Tasks for the coordinator".

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-17-26 14:58 | Claude (Claude Code) | First version. |
