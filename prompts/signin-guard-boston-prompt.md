# Resume prompt: One sign-in per page at Boston

Last Updated: 12-07-26 22:53 · Revision 0.1

| Rev | Date | Change |
|---|---|---|
| 0.1 | 12-07-26 22:53 | First version, written when production was switched on. |

Operating mode: DETAIL.

Switch `SIGNIN_GUARD` ("One sign-in per page", v0.403.0) on at Boston, as Doug ruled on 12-07-26 (option A). It is already on at the Association and in Cleveland's production. Background and status: `OPEN-ITEMS.md` #105.

1. Check that Boston has the release: `curl -s https://apps.bbmentors.org/healthz` must read version 0.403.0 or later. If it reads lower, stop and tell Doug; the release has not reached Boston yet.
2. Copy `prompts/signin-guard-production-runbook.html` to `prompts/signin-guard-boston-runbook.html`. Change the address to `https://apps.bbmentors.org` and the sign-in to one of Boston's CRM administrator sign-ins (ask Doug which one; never type a password), then fix the intro, the reason line and the expected version. Publish it with `publish_files`.
3. When Doug reports that the setting is saved, update #105 (close it if nothing else is owed) and the memory note `association-one-signin-per-browser.md`, then commit.
