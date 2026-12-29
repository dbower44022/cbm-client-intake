# resources/ — the Resources application, the chapter's side

Last Updated: 12-24-26 02:00 · Revision 0.5 — change log at the end.

Loaded when a session works in this folder. Plan: `prds/158-resources-design-plan.md` (RD1 to RD8), requirements `prds/158-resources-requirements.md` (RS1 to RS23). The central side, which holds every resource, is `central/resources/` (`central/CLAUDE.md`).

- **Behind `RESOURCES`**, read per request, and only while the central system, as last heard, offers API 1.7 (`service.connected`). Otherwise no entry on the home page, and the page and its API answer 404. The entry reads this chapter's own link and never asks the central system, so a central system that is down leaves the home page as it was, and the Resources page says so (`service.DOWN`).
- **`service.ask` is the one way out.** It takes who asks from the sign-in alone; a page's own `person` is never sent. The chapter's token stays in `reporting/service.py`.
- **This side decides nothing about who sees what**: `central.resources.service.visible` does. Never filter a resource by audience here.
- **Two gates, on the server**: every signed-in member; and, under `/resources/api/committee`, the team in `RESOURCES_COMMITTEE_TEAMS` (RS15; administrators pass). A new committee action goes under that path and calls `_committee`; a test calls every address there as an ordinary member.
- **A member is named by their internal user id.** Their name goes too only with what the central system keeps under the name of who did it (`named=True`): a suggestion and the committee's work. Never with a look, a download, a rating or a flag. The name beside a flag is read here (`service.member_names`).
- **A 401 is never passed on**: a refused chapter token is not the member's sign-in, and the page answers 401 by sending them away.
- **A file's address is asked for at the press and kept nowhere** (RD2). It reaches the page as `secretUrl`: `busy.js` keeps the last answers for a defect report and hides every value so named. Keep that name.
- **Sending a file** (`frontend/send.js`): straight to the storage, no time limit, a new link for each try, up to four tries when the line is cut, and a wait while the browser is offline. The store's CORS rule must allow the chapter's own address, `PUT`, with `content-type` and `x-amz-acl`.
- **A refused transcript can only be replaced** (`RS.STUCK`): no address of the chapter API takes a file off a draft, and a draft with a refused file cannot be published.
- **Search** is two things at once: the words a row shows, in the browser, and the central system's own search, which also reads the summary; its finds join the rows, best first (`lookInside`).
- **The grids are on the grid standard** (UI-31): `RS.grid` is the one place that declares a toolbar.
- **Publishing asks for a draft of the summary once**, when the version is opened for approval (RS11), and shows the central system's words when none was made. The chapter waits 95 seconds (`service.DRAFT_SECONDS`) and the page 110, longer than the central system takes. Past that, `service.Late` says that the draft is still being written, never that Resources are unavailable; the central system keeps a draft nobody waited for. **A draft that is not in the box is never published unread**: Publish then saves the box as it is, also when it is empty.

## A client's link (task 8)

Behind `RESOURCES_CLIENT_LINKS` as well as `RESOURCES` (`client.offered`), read per request; off, no tab and 404. The client's page is `client.py`, the mentor's side `client_link.py`.

- **The link's secret is in the one email and in the client's browser, nowhere else.** `client_link.send` makes it and sends the central system its hash; the CRM's copies of the email are written through `_Hiding`; no answer to a member's page carries it. On the client's page `secret.js`, the first script, moves it from `/resources/c/<secret>` to behind the `#`, and each request carries it in the body as `secretLink`, a name `busy.js` hides. `client._NoSecret` takes it out of the web server's log. A link pasted into a question, a note or the search loses its secret in `service.send`. **Never put it in an address the page asks for, and never load a script before `secret.js`.**
- **`client.gate` runs on every request**, not only when the page opens: the central system knows a link that was switched off or replaced, and only this chapter's CRM knows the engagement's close (RS14: `closeDate`, else the last change, plus `RESOURCES_CLIENT_GRACE_DAYS`). It fails closed. A changed last day is told to the central system, which then refuses by itself too.
- **A client is named to the central system by the hash alone** (`client.ask`), and `client.unnamed` takes their name, business, address and phone out of the search words and a problem's note. A new text a client can type goes through it.
- **An unknown link answers one thing**, whatever was wrong with it. The words for each kind of link are `client.CLOSED`.
- **Words for a client name nothing of ours**: `client._send` turns any fault of the chapter's or the central system's into `client.DOWN`.
- **What Send showed is what is sent**: the preview's `mark` covers the email, the address and the link that stops; a difference is refused. The words are the CRM template `ClientResourcesLink`, a named template, made by `scripts/seed_resources_link_template.py`; it must hold `[[resourcesLink]]`.
- **An email that does not go switches the new link off.** The earlier link has stopped by then, and the refusal says so.
- `links.js` and `links.css` draw the tab in Client Management and the list in Mentor Administration.
- Local copy: `scripts/dev/client_link_preview.py`. Tests: `tests/test_resources_client.py`, `tests/test_resources_client_browser.py`.

## The public page (task 9)

`public.py`, at `/resources/public/`, behind `RESOURCES_PUBLIC_PAGE` as well as `RESOURCES`, read per request; off, 404. It is made whole on the server (`public_frontend/page.html` is its frame), works without scripts, and wears the website's menu (`events.pages._nav_html`) and the webinars page's stylesheet, served at `site.css`.

- **No page's source carries the address of a file or of a video**, a public video's included. Opening is a POST; `public.js` reads the answer, and without it the browser is redirected.
- **A visitor is "the public" and nothing more** to the central system. Never send an address, a browser's name or a referrer with a question, and never set a cookie. `_NoVisitor` takes the address and the search words out of the web server's log line for these pages.
- **An id that is not on the held list is answered here without asking**, in the same words as an unknown one. `LIBRARY` holds the list for `RESOURCES_PUBLIC_CACHE_SECONDS` (never under a second) and a refusal for 10 seconds; opening a file always asks.
- **A view is counted by asking the central system for the resource.** A program that says it reads pages for a search engine gets the last answer and is not counted.
- **The limits** are constants in `public.py`, held in memory and so for each web process: `SEARCHES`, `VIEWS`, `OPENS`, and `DAY`, the bytes that a day's links may add up to. Past the first two the page still answers, from what it holds.
- **Visitors do not rate**: the requirements say so, and the central system refuses them.
- Local copy: `scripts/dev/public_resources_preview.py`. Tests: `tests/test_resources_public.py`, `tests/test_resources_public_browser.py`.

## The assistant: Describe what you need (task 10)

For members (a pop-up from the toolbar) and clients (a box above the search), never on the public page. The central side is `central/resources/assistant.py`, which chooses what Claude is given, holds the limits and checks the answer again. Here:

- **There only where the chapter's monthly limit is above 0** (`service.assistant_on`), and for clients where `RESOURCES_CLIENT_QUESTIONS` is above 0 too. Otherwise neither page shows it. The limit is the central administrator's to set, the number of questions the chapter's (RD7).
- **No client's name leaves this application in a question.** A client's goes through `client.unnamed`; a member's through `service.without_names`, with the people and businesses of their own Client Management list. Both lose every email address and telephone number. When the names cannot be read, the question goes nowhere. A member can still name somebody who is not their client: the page asks them not to.
- **The question and the answer are kept nowhere.** They travel as `secretQuestion` and `secretAnswer`, names that `busy.js` hides from a defect report, and are never logged. What the pages say is kept must stay true: change both texts with any change to it.
- **What Claude wrote is shown with `textContent`**, never as HTML. A test fails on `innerHTML` in either page script.
- **An answer is waited for 55 seconds** (`service._Patient`), longer than the central system gives Claude and shorter than the page waits. A draft summary has a wait of its own (`service._way`); the other calls keep their 15.
- **The 80 percent warning** arrives with an answer to a question or a draft summary, once a month, as `chapterWarning`. `service.send` takes it out and sends it to the alert address; the person asking never sees it.
- Which model: `scripts/resources_assistant_compare.py`, a dry run unless `--apply`, which is paid for.
- Local copy, with a stand-in for Claude: `scripts/dev/assistant_preview.py`. Tests: `tests/test_resources_assistant.py`, `tests/test_resources_assistant_browser.py`, `tests/test_resources_assistant_compare.py`.

## The View screen of a resource (UI-25)

Header: the title; Type and size, Category, For, From, On our chapter's list, Version and date (all *Always shown*; Category *Shown when filled*). Then: the video (*for a video*); About, with Description and What is inside (*Always shown*); Rating; Problems you reported (*Shown when filled*); Versions, newest first.

## Files

- `service.py` (the gates, the question, the refusals in words), `router.py` (`/resources/api`), `frontend/app.js` (lists and a resource's page), `committee.js` (the committee, and the page of a resource for those working on it), `send.js`.
- Mounted by `core/app.py`; the entry is `portal.router._resources_tile`.
- Local copy: `scripts/dev/resources_preview.py`. With everything on, to walk from one part to the next: `scripts/dev/resources_all_preview.py`. Tests: `tests/test_resources_app.py`, `tests/test_resources_app_browser.py`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.5 | 12-24-26 02:00 | Claude (Claude Code, helper 158-loose-ends) | The wait for a draft summary, the warning in `service.send`, a pasted link, the local copy of everything (topic 158, after tasks 8 to 10). |
| 0.4 | 12-24-26 01:37 | Claude (Claude Code, helper 158-assistant) | *The assistant* (topic 158, task 10). |
| 0.3 | 12-24-26 01:17 | Claude (Claude Code, helper 158-public-page) | *The public page* (topic 158, task 9). |
| 0.2 | 12-24-26 01:02 | Claude (Claude Code, helper 158-client-link) | *A client's link* (topic 158, task 8). |
| 0.1 | 12-23-26 23:03 | Claude (Claude Code, helper 158-members-app) | First version, with the application (topic 158, task 7). |
