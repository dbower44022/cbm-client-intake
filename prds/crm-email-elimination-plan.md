# Plan: the CRM sends no email

Last Updated: 12-09-26 01:15 · Revision 0.8 (the floor lowered to 6; stop 2 running) · Operating mode: DETAIL

## 1. Purpose

Every email the system sends goes through the application's own connection to Google (the Gmail application programming interface (API), under the service account's domain-wide delegation). The CRM sends none. When this plan is finished, each CRM's outgoing mail can be switched off.

Why it matters: a new DigitalOcean account blocks outgoing mail-server ports, so every new chapter's CRM cannot send until DigitalOcean support lifts the block (the Association waited on ticket #12995782 from 11-10-26, and its welcome email timed out at User Administration stop 3 on 12-03-26). The application's Gmail connection is not affected by that block. Removing the CRM's mail removes a chapter setup step and a failure that is hard to see.

## 2. What the CRM sends today (verified 12-07-26)

Read on the Association's CRM (as `crm.config`) and on Cleveland's production CRM (from inside production's web container, as the provisioning administrator). The two are configured the same way.

The CRM's own system mail server is empty. Everything it sends goes through one group email account (info@cbmentors.org in Cleveland, info@mentorsassociation.org at the Association), marked as the system account, with sending through smtp.gmail.com switched on and shared with every user.

Assignment notifications are off CRM-wide. Stream notifications reach Case records only, which nothing uses. There is no mass email, no personal email account and no email reminder. Cleveland's production has one workflow, `EngagementTotalSessionCount`, which sends nothing; the Association has no Advanced Pack. Boston and Lakeside are not checked yet.

The application makes the CRM send mail in six places:

| # | Place | Call | What the CRM sends |
|---|---|---|---|
| 1 | Portal sign-in, "Forgot your password?" | `assignments/auth.py` → `User/passwordChangeRequest` | a password-change link |
| 2 | My settings, "Email me a reset link instead" | `mysettings/router.py` → the same call | a password-change link |
| 3 | User Administration, Send password link | `users/service.send_password_link` → `UserSecurity/password/recovery` | a password-change link |
| 4 | User Administration, Generate password | `users/service.generate_password` → `UserSecurity/password/generate` | a new password, in the email |
| 5 | User Administration, New account with "Email the sign-in" | `users/service` create with `sendAccessInfo` | the welcome email with sign-in details |
| 6 | Mentor Administration, provisioning a login | `mentoradmin/service` create with `sendAccessInfo` | the same welcome email |

Not yet checked: whether anyone sends email from EspoCRM's own screens through the shared info@ account. A read-only count of Email records the application did not write answers it before § 5's switch-off.

## 3. Decisions

### E1. How a person gets a new password — RULED A (Doug, 12-07-26)

**Question.** When someone forgets their password, or gets a new login, what do they receive in their inbox, now that the CRM no longer sends it?

**Example.** Joe Mentor clicks "Forgot your password?" on the portal. Today the CRM emails him its own link and its own new-password page.

**Options.**

- **A. The application's own set-password link.** Joe receives an email from info@ through Gmail with a link to the application. The link opens an application page where he chooses a password. The application checks the CRM's password rules and sets the password through its provisioning administrator account. The link works once and expires.
- **B. A temporary password in the email.** The application makes a random password, sets it through the administrator account, and emails it to Joe through Gmail. Joe signs in with it and should change it in My settings.
- **C. Keep the CRM sending.** Nothing is built. Each chapter keeps its CRM's mail working, including the DigitalOcean support ticket for every new account.

**Why it matters.** This is sign-in security. Under A and B the application, not the CRM, decides who may set a password. The application already holds an administrator account that can create users and set passwords, so the power is not new. What is new is a page anyone can reach that sets a password when given a valid link.

**Cost of A.** The most work: a link table, a public page, rate limits, and a security review. The application must keep the CRM's password rules and its "no exposure" behaviour (the same answer whether or not the account exists).

**Recommendation: A.** No password ever sits in an inbox, and the person's experience is the same as today's.

**Follow-on detail (decided under A, announced, not for ruling).**

- The link is a random token. Only its hash is stored, in a new application database table. One use only. A reset link expires in 2 hours; a welcome link in 7 days.
- "Forgot your password?" answers in the same words whether or not the account exists. It is limited per address and per network address.
- Password rules are read live from the CRM, as My settings already does.
- Administrator accounts follow the CRM's own `passwordRecoveryForAdminDisabled` setting. API users are refused, as they are today.
- Mail is sent as the shared info@ identity, the staff-tool sender. An address on the Sandbox address domain is refused by the existing guard.
- Using a link and setting a password are both recorded in `CActionLog` with no value: "Password set by link", never the password.
- Generate password (place 4) becomes: set an unusable random password at once, so the old one stops working, then send a set-password link. No password is ever emailed.
- Everything sits behind one switch, `APP_PASSWORD_MAIL`, off by default. With the switch off, all six places keep calling the CRM exactly as today. Rollback is switching it off.

### E2. Switching off each CRM's mail — decided, announced

After the six places run on the application in production, sending on the info@ group account is switched off one CRM at a time. Each switch-off needs Doug's go in words for that CRM ([[server-changes-need-explicit-go]]). It can be undone by ticking the box again.

## 4. Architecture (under E1 = A)

New package `passwords/`: `service.py` (token create, check, use; the CRM password set through `core/admin_client.py`), `router.py` (`POST /api/passwords/forgot`, `GET /password/{token}`, `POST /api/passwords/{token}`), `mail.py` (the two emails through `core/gmail.py`), `frontend/` (the set-password page, public, with `busy.js`, `{{org}}` and `{{abbr}}`). Migration `0059_password_link`. The six places call `passwords.service` when the switch is on.

## 5. Phases and stopping points

Work stops for Doug's go-ahead after each stop below. Between two stops, work proceeds without asking.

1. **Phase 0 — prove the CRM side on the Association.** Read-only first, then on a throwaway account made for the test and deleted after it (never a training sign-in, whose password is in Doug's password manager): an administrator API update sets a password on EspoCRM 10.1.5; whether existing sign-ins survive the change; a User created with neither password nor `sendAccessInfo` can later be given one. **Stop 0:** the findings.
2. **Phase 1 — the engine.** Table, migration, set-password page, the two emails, the switch, tests, and place 3 (User Administration's *Send password link*) as its first caller, so stop 1 has a way to send a link. Built 12-07-26 as v0.404.0. **Stop 1 passed 12-07-26** (Doug, every step of https://claude.ai/artifact/Stg7FWRaTybzZbVMQiM5pn; the switch stays on at the Association). **Stop 1:** Doug sets a password by link on the Association with a sign-in that has a real address.
3. **Phase 2 — the other three reset places** (1, 2 and 4 above), and the minimum as a setting. Built 12-07-26. *Forgot your password?* answers in the same words whether or not the sign-in exists and does its work after answering. *Generate password* (shown as *Stop the password and email a link* while the switch is on) replaces the password with an unusable one before the link goes; no password is emailed. **Stop 2:** each one tried live on the Association. Shipped as v0.407.0, live on the Association 12-08-26 00:06. **Stop 2 waits on a ruling**: the second account for *Stop the password* (`OPEN-ITEMS.md` #107 (1)).
4. **Phase 3 — the two welcome places** (5 and 6). **Stop 3:** a new account and a mentor provisioning tried on the Association.
5. **Phase 4 — the documents** (`user-administration.md`, `my-settings.md`, `SYSTEM-SETTINGS-SETUP.md`, the chapter deployment guide's mail step) **and production.** **Stop 4:** the switch on in production, after Doug's go.
6. **Phase 5 — CRM mail off.** The count of Email records sent from EspoCRM's own screens first; then each CRM, one at a time (E2). **Stop 5:** all CRMs done.

## 5a. Phase 0 findings (12-07-26 21:49, the Association's CRM, EspoCRM 10.1.5)

Tried on a throwaway regular account, `pwprobe.claude`, made for the test and deleted after it. No training sign-in was touched.

- A User created with neither a password nor `sendAccessInfo` is accepted (200) and cannot sign in (401). A welcome link can therefore follow the create.
- An administrator `PUT User/{id}` with `password` and `passwordConfirm` sets the password (200), and the new password signs in at once.
- **Setting a password ends every existing sign-in of that account**: the token made before the change answered 401 after it, and the old password stopped working. A reset therefore also signs the person out of the application at its next CRM call. That is the intended effect for places 1 to 4.
- **The CRM does not check its own password rules on an administrator set**: a one-letter password was accepted. The application must check them itself before it sets anything. The Association's CRM has no rules configured at all (every `passwordStrength*` setting empty).

Consequence for the build: the set-password page applies the CRM's rules when it has any, and never less than a floor. With no floor, a one-letter password would be accepted on the Association. **The floor is a setting** (Doug, 12-07-26): `PASSWORD_MIN_LENGTH`, System Settings → Email → Sign-in emails → *Minimum password length*, default 10, refused below 6 at save and never read below 6 (lowered from 8 by Doug, 12-09-26, v0.422.1).

## 6. Risks

- A bug in the set-password page is a sign-in takeover. Mitigation: hashed single-use tokens, short expiry, rate limits, a focused security review before stop 1.
- A Gmail delegation outage stops password resets. That is the same failure that already stops every other application email; the switch-off is the rollback.
- Phase 0 may show the CRM ends existing sign-ins when an administrator sets a password. That is acceptable for a reset; for place 4 it is the intent.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.8 | 12-09-26 01:15 | Claude (Claude Code) | #107 (1) ruled 1 (Doug, 12-09-26 00:27): `pwtest.stop2` made on the Association for stop 2 (id `3f31610d98821e020`, 00:56). The floor of *Minimum password length* lowered from 8 to 6 (Doug, 12-09-26, v0.422.1); default still 10. |
| 0.7 | 12-08-26 00:11 | Claude (Claude Code) | Phase 2 live on the Association (v0.407.0); stop 2 waits on the second-account ruling. |
| 0.6 | 12-07-26 23:17 | Claude (Claude Code) | Phase 2 built; the minimum length a setting (Doug). |
| 0.5 | 12-07-26 22:52 | Claude (Claude Code) | Stop 1 passed on the Association (Doug). |
| 0.4 | 12-07-26 22:14 | Claude (Claude Code) | Phase 1 built (v0.404.0). Place 3 moved into phase 1 as the engine's first caller. |
| 0.3 | 12-07-26 21:49 | Claude (Claude Code) | Phase 0 done: § 5a. Admin set works, ends existing sign-ins, skips the CRM's password rules; a 10-character floor announced. |
| 0.2 | 12-07-26 21:49 | Claude (Claude Code) | E1 ruled A by Doug. Phase 0 uses a throwaway account, not a training sign-in. |
| 0.1 | 12-07-26 21:48 | Claude (Claude Code) | First draft, from the read-only mail checks on the Association's and Cleveland production's CRMs (12-07-26). E1 awaits Doug's ruling. |
