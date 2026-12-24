# resources/ — the Resources application, the chapter's side

Last Updated: 12-23-26 23:03 · Revision 0.1 — change log at the end.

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
- **Publishing asks for a draft of the summary once**, when the version is opened for approval (RS11), and shows the central system's words when none was made.

## The View screen of a resource (UI-25)

Header: the title; Type and size, Category, For, From, On our chapter's list, Version and date (all *Always shown*; Category *Shown when filled*). Then: the video (*for a video*); About, with Description and What is inside (*Always shown*); Rating; Problems you reported (*Shown when filled*); Versions, newest first.

## Files

- `service.py` (the gates, the question, the refusals in words), `router.py` (`/resources/api`), `frontend/app.js` (lists and a resource's page), `committee.js` (the committee, and the page of a resource for those working on it), `send.js`.
- Mounted by `core/app.py`; the entry is `portal.router._resources_tile`.
- Local copy: `scripts/dev/resources_preview.py`. Tests: `tests/test_resources_app.py`, `tests/test_resources_app_browser.py`.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-23-26 23:03 | Claude (Claude Code, helper 158-members-app) | First version, with the application (topic 158, task 7). |
