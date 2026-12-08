# Resume prompt — duplicate mentor profiles (#104)

Last Updated: 12-08-26 00:10 · Revision 0.1 — see change log at the end.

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
