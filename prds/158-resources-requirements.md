# Resources — Level 1 requirements

Last Updated: 12-22-26 23:52 · Revision 0.4 (draft) · Doug Bower

This is the repository’s copy of the requirements document “Resources — Level 1 requirements”, revision 0.3. It differs from that source only where a note in square brackets and italics says so, and in this header and the last row of the change log. Rulings RD7 and RD8 are recorded in `prds/158-resources-design-plan.md`.

## Where we stopped

Rulings RS1 to RS7 are agreed. Next steps: Doug reviews the Records and Screens drafts; a technical design session settles storage, transfer and serving.

## The problem, in Doug’s words

A resource is “a file of some type that is shared in a new resources directory on the website and in the application”: for example a word processing template, a presentation template, or presentations used as resources for clients. There are internal and external resources. Resources are shared among all chapters through the central system: “any chapter can create their own local resource, or go to the central services list of resources and pull some of those down and add them to their chapter list of resources.”

## Facts found

- **Nothing called resources exists yet** (verified by searching the repository, 12-20-26).
- **Training courses already follow the central-list pattern** (verified, courses plan rulings D1 to D12): the central system holds the published courses, chapters fetch and keep a copy, a chapter can hide one, a separate approver role exists, nothing is deleted centrally.
- **The chapter website menu already names a Resources page** (verified, website menu setting). Today that page is edited by hand.
- **The event record carries a link named “resources”** (inferred, not checked): built before the application took events over; what it points to is unknown.
- **“Shared resources such as mentors” in the central services plan means sharing people, not files** (verified, ruling CS6). The two must not be confused.
- **Clients cannot sign in anywhere** (verified, evaluation ruling BE4, “No client login”); they reach their surveys by a personal link.

## Rulings

- **RS1 — Three audiences.** Internal: “mentor or any member of a chapter”. External public: “anybody can see it”. External registered: “they have to be a client”.
- **RS2 — Clients reach their resources by a personal link**, tied to their engagement, with no sign-in. Doug: “Personal link.”
- **RS3 — A named team manages each chapter’s list.** Doug: “We need a named team to make sure we improve quality… make sure that these are high quality resources so they can be shared without worry about… having something that will be damaging to our reputation.” This is the governing principle of the whole feature.
- **RS4 — A chapter submits a resource to the central list; a central reviewer approves it** before any other chapter can pull it. Doug: “Submit and approve.”
- **RS5 — A pulled copy follows the central version.** When a revision is approved centrally, every chapter’s copy updates automatically. A chapter does not edit a pulled copy; tailoring means making its own local resource.
- **RS6 — Full version control.** Doug: “there’s full version control on this to keep track of exactly what happened, so a chapter can go back and see what changed.”
- **RS7 — Public resources are on a page the application serves**, as the webinars pages are, with the chapter website’s own menu across the top; the website’s Resources menu entry links to it. Doug: “The app page.”
- **RS8 — Members use a new Resources application** in the row of applications, built for searching and reviewing resources; the named team manages the list from the same application. Doug: “there needs to be some app that they can go search and review all the resources out there. It can’t be just a panel on the home page. It’s going to have to be something more sophisticated.”
- **RS9 — Members and clients search everything; the local list is what the chapter publishes.** A mentor or a client can search every approved resource, the chapter’s own and the whole central list. The chapter’s local list is the set the chapter publishes on its own website, and the chapter committee decides what goes on it. Doug: “the client or the mentor can search anywhere to see any content, the local list is primarily for what will be published on the local site… it would still be up to the chapter committee to decide what they want on their local resources.” Inferred, to confirm: a client still sees only client and public resources, never internal ones. *[Added to the source, ruling RD8: the inference is confirmed. A client never sees a resource marked for members only, with no exception.]*
- **RS10 — One central category list, plus an artificial intelligence (AI) search assistant.** The central committee owns the category list and every resource picks from it. A person can also describe what they need in their own words, and an AI assistant goes through the content and recommends resources. Doug: “Central list, but with AI searching, so we can invoke an agent to explain what you’re looking for and have it go through all the content and come up with some recommendations.”
- **RS11 — The AI assistant reads each file’s content once, at approval,** and keeps a summary of what is inside; questions are answered from those summaries. The committee checks the summary as part of its review. Doug: “Once at approval.”
- **RS12 — Members and clients use the AI assistant; the public does not.** Members use it in the Resources application; a client uses it on the page their personal link opens. Two spending limits apply: a monthly limit per chapter, and a smaller limit per client, so no one client can run up the cost. A client who reaches the limit is told so and pointed to their mentor. The per-client limit also bounds the harm of a forwarded link. Public visitors browse by category. Doug asked for the per-client limit and approved the whole: “Yes.”
- **RS13 — The mentor sends the client’s personal link**, from Client Management, when they choose. Nothing is sent automatically in this first version; automatic sending stays open for later. Doug: “Let’s start with the mentor has to send it… that allows us to roll this out and see how it works before we make it universal.”
- **RS14 — A client’s link keeps working for a grace period after the engagement closes**, set by each chapter, 90 days to start. The per-client spending limit still applies. Doug: “Grace period set by chapter.”
- **RS15 — The chapter committee is the chapter’s marketing administration team**, the team that already manages events, marketing and submissions. The team is a setting, so a chapter can point it at another team later. Cost, named when decided: a member put on the committee also gains that team’s other powers. Doug: “Leave it under the marketing.”
- **RS16 — The central committee is the existing central Committee role**, the group that already approves the network’s defect reports and enhancement requests. No one approves a resource their own chapter submitted. A separate approver role can be split off later if the load grows. Doug: “Let’s just go with the central committee for now.”
- **RS17 — Ratings and flags.** A person using a resource can rate it and can flag a problem with it. A flag goes to the committee that owns the resource, the chapter committee or the central Committee. Ratings help order search results. Doug: “Ratings and flags.”
- **RS18 — Everyone sees a resource’s ratings**, the public page included. Cost, named when decided: a low rating on a public resource is visible to anyone. Doug: “Everybody.”
- **RS19 — A mentor can switch off a client’s link at any time.** It stops working at once. Sending the link again makes a new link; the old one stays off. Doug: “A mentor should have the ability to automatically discontinue any link whenever they want.”
- **RS20 — Every resource is kept once, on the central system.** A chapter keeps no copies. Each chapter’s list, its public page and its client pages are a filter over the one central set. The central system is run as a more capable, well-backed-up server, in place of a similar server in every chapter. Storage and download costs are shared as a flat amount per chapter, and are measured per chapter only if they grow large enough to matter. This replaces the earlier announced decision to copy published resources to each chapter. Cost, named when decided: if the central system is down, every chapter’s resources, public page and client links are down with it. Doug: “store everything on the central server, and all the chapters just basically have a list that filters out the content they want”; “If the cost is small enough, I don’t think it’s worth the effort to track.”
- **RS21 — Every view and download is recorded.** Who opened which resource, which version, and when, for members and clients alike. A client’s record shows exactly what they viewed and when; a member’s does the same. Doug: “tracking who’s accessed resources and making sure that we can look at a client record and then see exactly what and when they viewed the resources.”
- **RS22 — Videos are resources.** A video resource points to a video rather than holding a file. Public videos may sit on a public video site. A members-only or clients-only video, such as the internal ethics video, is never on a public site: it plays only inside the applications, for someone allowed to see it. Doug: “our internal ethics video, that’s something we wouldn’t want on [a public video site].”
- **RS23 — No separate learning system.** Training completion stays in the existing training courses; resource access is covered by RS21. Doug agreed: “Yes.”

## Decided without a stop (announced)

- **Retiring a resource.** A central resource is retired, never deleted, by the central Committee, as courses are. It leaves every chapter’s list on the next update; its version history stays.
- **A member suggests a resource.** Any member can send a file to the chapter committee from the Resources application, with a note. The committee decides whether to publish it locally or submit it centrally.
- **Who sees version history.** Everyone who can see a resource can see its versions and what changed.
- **Who can rate.** Members and clients rate; a public visitor sees ratings but cannot rate, because an unnamed visitor’s rating cannot be checked. One person, one rating per resource, changeable.
- **Ratings across the network.** A central resource carries one rating, gathered from every chapter that uses it.

## Open, to settle later

- To confirm: a client sees only Clients and Public resources, never Members ones (inferred under RS9). *[Added to the source, ruling RD8: confirmed, so this point is no longer open.]*
- What the event record’s “resources” link holds, and whether it should point at these resources.
- The starting category list, for the central Committee to write.
- The starting spending limits, per chapter and per client.

## Records (draft for review)

Nine records carry the feature. Every record and every file is kept once, on the central system (RS20). A chapter’s own resources are marked as the chapter’s, and its published list is a filter over the whole set.

- **Resource.** Title; description, written for the reader and required; category, picked from the central list (RS10); audience: Members, Clients or Public (RS1); owner: the chapter that made it, or central; status: Draft, Submitted, Published or Retired; current version; content summary, written by the AI assistant at approval and checked by the committee (RS11); rating, as average and count (RS17).
- **Resource version.** Version number; the file, or for a video the video it points to (RS22); a change note saying what changed, required; who approved it and when. Every version is kept (RS6).
- **Submission to central.** The resource; the submitting chapter and person; status: Waiting, Approved, Returned with a note, or Declined; the Committee member who decided, never from the submitting chapter (RS16); the decision note. When approved, the chapter’s own resource becomes the central resource, and the chapter’s entry follows it from then on (RS5).
- **Chapter list entry.** One per resource the chapter publishes, local or central (RS9); who published it and when. Taking a resource off the list ends the entry; the resource itself stays.
- **Rating.** The resource, the person (a member or a client), one to five stars, the date. One per person per resource, changeable.
- **Flag.** The resource and version; who raised it and their note; the committee that owns it; status: Open, Fixed or Not a problem, with the committee’s reply.
- **Client resources link.** The engagement; the mentor who sent it and when (RS13); status: Active, Expired or Switched off, with who switched it off and when (RS19); the expiry date, which is the engagement’s close plus the chapter’s grace period (RS14); the client’s assistant questions this month, against the per-client limit (RS12).
- **Category.** Name and a one-line description. The central Committee owns the list.
- **Access record.** Who (a member, or a client through their link), which resource and version, view or download, and when (RS21). For a video, the opening of its page.

Each chapter’s settings add three values: the committee team (RS15, the marketing administration team to start), the grace period in days (90 to start), and the per-client limit. *[Changed from the source, ruling RD7: the source said four values and also listed “the chapter’s monthly assistant limit”. The central administrator sets each chapter’s monthly dollar limit; each chapter sets its own number of questions per client.]*

## Screens (draft for review)

Seven places show resources. Five are new; two add to screens that exist.

1. **The Resources application, for every member** (RS8). A search box and a category filter at the top, with a switch between *Our chapter* and *All chapters* (RS9). Beside it, the assistant: “Describe what you need”, answered with recommended resources and why each fits (RS10). Each result shows title, category, audience, rating, and whether this chapter publishes it. A resource’s page shows the description, the download, the rating with the person’s own stars, *Flag a problem*, and the version history with each change note (RS6). *Suggest a resource* sends a file and a note to the chapter committee.
2. **The chapter committee’s tools, inside the same application** (RS3, RS15), seen only by the committee team. Add a local resource. Publish or unpublish any resource on the chapter’s list, including a central one. Submit a local resource to central. Three queues: members’ suggestions, open flags on the chapter’s own resources, and submissions with their central decision.
3. **The central Committee’s review, on the central system** (RS4, RS16). Submissions waiting, never shown to a member of the submitting chapter as theirs to decide. A submission’s page shows the file, the assistant’s content summary to check (RS11), and Approve, Return with a note, or Decline. Also: publish a revision of a central resource (RS5), retire a resource, open flags on central resources, and the category list.
4. **The public page, served by the application** (RS7), with the chapter website’s own menu across the top. The chapter’s published Public resources, a category filter and a keyword search, the ratings (RS18), and the download. No assistant and no rating by visitors (RS12).
5. **The client’s page, opened by the personal link** (RS2). Resources for Clients and the Public, the chapter’s and the central list’s (RS9). The assistant, within the per-client limit; at the limit, a message that points to the mentor (RS12). The client can rate and flag. An expired link opens a page saying so, with the chapter’s contact.
6. **Client Management, added to the client’s page**: *Send resources link*, which emails the link to the client as the mentor (RS13), and shows when it was sent and when it expires (RS14); “Switch off link”, which stops it at once (RS19); and the list of resources the client has viewed or downloaded, with dates (RS21).
7. **System Settings, added**: the three chapter settings named under Records. *[Changed from the source, ruling RD7: the source said four.]*

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 0.1 | 12-20-26 17:26 | Claude | First draft: problem, facts, rulings RS1 to RS6. |
| 0.2 | 12-20-26 17:45 | Claude | Rulings RS7 to RS19; decisions announced without a stop; Records and Screens drafted for review; open items brought up to date. |
| 0.3 | 12-20-26 18:03 | Claude | Rulings RS20 to RS23 from the architecture discussion: one central copy of everything (replacing copies in each chapter), access record, videos, no separate learning system. Records and Screens updated to match. |
| 0.4 | 12-22-26 23:52 | Claude (helper 158-requirements) | Copied into the repository from the shared document “Resources — Level 1 requirements”, revision 0.3 (identifier 18Th6GoyYNknzFfyjx8RvU). Two changes, each marked where it is made: three chapter settings, not four (ruling RD7), and the inference under RS9 confirmed (ruling RD8). |
