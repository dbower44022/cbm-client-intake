# 141 · Marketing lists by any field — tester brief: the CRM database connection settings

Last Updated: 12-18-26 00:53 · Revision 0.1 — change log at the end.

Role: tester (`coordination/tester.md`, which obeys `coordination/helper.md`). Topic 141-list-contact-fields. Runbook: "141 — the CRM database connection settings" (the coordinator publishes it and gives the link; draft at `/tmp/claude-1000/s/461702473831/scratchpad/rb141/index.html`). Its sections 1 and 3 are yours; section 2 is Doug's.

## What this is

The Association's application will read its CRM's own database, read-only, for marketing lists built from any field. The database user `cbm_reader` exists, the port listens on the CRM server's private address only, and the application is on the private network (`prds/141-crm-database-access-plan.md`; changes (a) to (d) applied by 12-17-26). Five settings on System Settings tell the application how to connect. You enter three, check the fourth, and leave the password to Doug.

## Before Doug: runbook section 1 (steps 1.1 to 1.14)

1. Check the runbook first (`tester.md`, "What a tester does", 1): every name in sections 1 to 3 against what System Settings shows today. The page's words were read from its code, not from the screen. A name that differs goes back to the coordinator, not to Doug.
2. `uv run python scripts/tester/browser.py start --as tester.admin@bma.test`, then `open /setup`.
3. Set, in this order, each with its reason, by the runbook: **CRM database address** `10.108.0.2`; **CRM database name** `espocrm`; **CRM database user** `cbm_reader`. **CRM database port**: read only; it must read 3306. **CRM database query time limit**: read only; 10 s.
4. These three saves are live changes on the Association. Make them only once the coordinator's brief to you says Doug's go is recorded for them, or that the coordinator applies its standing approval (`coordinator.md`, "Staying responsive" rule 7: each can be undone by Reset to deployment value, and nothing connects until the password is set).
5. Stop. Report the three messages shown after Save, word for word, and the port's value. Then `stop` the browser.

If any of the address, name or user already holds a value, or the password reads "set", change nothing and report every row's value.

## You never touch: runbook section 2

The password. You never open `/root/.cbm-crm-db-reader`, never see, hold, paste or type its contents, and never open the CRM database password pop-up. Doug copies it to his clipboard by a command that prints nothing and pastes it himself.

## After Doug answers: runbook section 3 (steps 3.1 to 3.11)

1. Browser, as Tester Admin: read the six rows (address 10.108.0.2, port 3306, name espocrm, user cbm_reader, password "set", limit 10 s). Re-save **CRM database user** with its value unchanged (`cbm_reader`) and the reason "#141: check the connection again after the password"; read the message, which should say "Connected, encrypted and read-only. This user can read N tables." Read the History tab: the password's row reads "(secret set)" and nothing more.
2. Terminal, on Doug's desktop computer (host name doug-System-Product-Name), in `~/Dropbox/Projects/cbm-client-intake`: `nc -zv -w 5 104.131.180.52 3306` must time out or be refused; the CRM's address must answer 200.
3. Step 3.11, the refused write: it signs in to the CRM server as root with Doug's key and runs `mariadb` as `cbm_reader`, the password read on the server from its file and never shown. Run it only on the coordinator's word, at least ten minutes after Doug's step 2.3, and once only (`prds/141-crm-database-access-plan.md`: several ssh connections in a minute are followed by about ten minutes of time-outs). Expected: `ERROR 1142 (42000)` … `CREATE command denied`. Output empty means the write succeeded: report at once.
4. `stop` the browser. Report in the form of `tester.md`, "Its report".

## Where you stop

After step 1.14, and after step 3.11. You never set the password, never change the port or the time limit, never switch on Campaign list query, and never reset a setting unless the coordinator tells you to undo one.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-18-26 00:53 | Claude (Claude Code) | First version, by the helper for topic 141, with the runbook's revision 0.1, by "Staying responsive" rule 9 (Doug, 12-18-26). |
