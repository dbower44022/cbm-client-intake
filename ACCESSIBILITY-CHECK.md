# Running the accessibility check

Last Updated: 12-13-26 22:53 · Revision 0.2 — change log at the end.

How to check the applications against WCAG 2.2 level AA with the automated checker `axe` (`UI-STANDARDS.md` UI-34). The check runs on request, when several user interface changes have built up, never on every build. It finds only part of the real problems, so UI-34's rules are also checked by review.

## What the check does

On one page at a time, a short script loads `axe` into the page from a public library address (cdnjs), checks the page as it stands, and lists each failure: the rule, how serious it is, how many places on the page break it, and a short description. Nothing is sent anywhere and nothing on the page changes.

## Running it on one page

1. Open the page in Chrome, signed in as the person whose view you are checking, with the UI standards switches on.
2. Open Chrome's console: press Ctrl+Shift+J.
3. Paste the script below and press Enter.
4. Wait for the line **axe: done**, then copy the table into the findings list.

```
(async()=>{if(!window.axe){await new Promise((ok,no)=>{const s=document.createElement('script');s.src='https://cdnjs.cloudflare.com/ajax/libs/axe-core/4.10.2/axe.min.js';s.onload=ok;s.onerror=no;document.head.appendChild(s);});}const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}});console.table(r.violations.map(v=>({rule:v.id,impact:v.impact,places:v.nodes.length,what:v.help})));console.log('axe: done,',r.violations.length,'rules failed on',location.pathname);})();
```

## Which pages

Every staff and mentor application's main page, and one record page of each kind: the home page, Client Administration, Client Management (the list and a record), Partner Management, Funder Management, Mentor Administration (the list and a mentor), My Profile, the Workspace Directories (each grid and a Company record), My Email, Submission Admin, Analytics, Event Administration, System Settings, Server Administration, User Administration, My Settings, a course page and the Training Center, and the Help pop-up open over a page.

## Recording the findings

Each finding is fixed, or recorded with its reason in `prds/ui-standards-build-choices.md` under a heading for that run, so the next run can tell new failures from known ones.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.2 | 12-13-26 22:53 | Claude (Claude Code) | The page My Mentor Profile is named My Profile (Doug, 12-13-26; `prds/my-profile-plan.md`, MP1). Nothing else changed. |
| 0.1 | 12-10-26 04:00 | Claude (Claude Code) | Created for phase 9 of `prds/ui-standards-build-plan.md`. |
