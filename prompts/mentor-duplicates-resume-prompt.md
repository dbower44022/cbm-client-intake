# Resume prompt — duplicate mentor profiles (#104)

Last Updated: 12-08-26 01:27 · Revision 0.2 — see change log at the end.

**Done — do not paste.** Every step below was completed on 12-08-26: section 4 passed, the eight test records were deleted from the Association's CRM, and the hold was switched on in Cleveland's production (Doug, option A). The one thing still owed is the hold at Boston and Lakeside, at their System Settings, after the 12-13 release; it is tracked in `OPEN-ITEMS.md` #104.

Operating mode: DETAIL (the repository's default).

Paste everything below the line into a new Claude Code session opened in `~/Dropbox/Projects/cbm-client-intake`.

---

We are finishing `OPEN-ITEMS.md` #104, repeat volunteer applications held instead of making a second mentor profile. Read #104, the root `CLAUDE.md` bullet "A volunteer who already has a mentor profile is held", and `ops/CLAUDE.md` before acting.

**What is settled.** The hold (`VOLUNTEER_PROFILE_HOLD`, v0.401.0) stops the volunteer form before any write when the sender's Contact already links a mentor profile, or a profile's BMA email is the address. Submission Admin's *Profile ▾* → *Make a second profile anyway* works only for a BMA-email match; a Contact match is refused (Doug, 12-07-26, option B, v0.402.1). The hold is on at the Business Mentors Association's system, off everywhere else. `CBM_EMAIL_LOCK` and `LOGIN_REPAIR_GUARDS` are on at the Association.

**What is owed, in this order.**

1. The stop 3 runbook's section 4 (https://claude.ai/artifact/3GHjoD927UDZctV4JnT9rT, revision 0.3): application **2f25b55a** waits in the Association's Submission Admin under the near-duplicate hold. Doug approves it; it should come back held as a Contact match naming `CMentorProfile/7a44500aa1a74fad5`, and *Make a second profile anyway* should be refused with the red message. Then Doug discards it. Confirm in the CRM that Holly Check still has exactly two profiles. The CRM reads use `--env-file ~/.config/cbm-bma/bma.env` credentials, loaded with `scripts/sandbox/targets.load_env_file`, never with a shell.
2. Ask Doug's yes, then delete the test records on the Association's CRM through its API: the list is in #104. Record the deletion in #104.
3. Ask whether production and the chapters get the hold (System Settings → *Hold repeat volunteer applications*).

Start by stating the mode and the files loaded, then read #104, then ask Doug to run section 4.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-08-26 00:10 | Claude (Claude Code) | Written when Doug closed the session before section 4. |
| 0.2 | 12-08-26 01:27 | Claude (Claude Code) | Marked done: all three steps completed 12-08-26; only the chapters' switch after 12-13 remains, in #104. |
