# Event Administration — user guide

Last Updated: 01-01-27 12:58 · Revision 1.9 — change log at the end.

The staff tool for CBM's **workshop and webinar programme**: create events, take
registrations, track who actually turned up, and publish the recording. It is
**not** a public form — the public side is the website's Webinars page.

- **URL:** `/events/` (page title **"Event Administration"**).
- **Who can use it:** staff who sign in at the portal and belong to the
  **Marketing Admin Team** (admins always allowed).
- **What it edits:** the `CEvent` record and its `CEventRegistration` records.
- All reads and writes run as the **logged-in staff user**, so EspoCRM enforces
  your permissions and records you as the person who made the change.

> **Read this first, it is the one rule that matters.**
> `CEvent` is also CBM's general calendar entity — it holds internal team
> meetings and copies of mentoring sessions. **Nothing is shown anywhere — the
> website or the portal — unless "Show this event" is ticked.** Once it is, the
> **Audience** decides where it appears (Public: the website and the portal;
> Internal: the portal only), and **Display from** decides when. See *Who sees an
> event, where, and when* below.

---

## The event list

**The list opens on "Needs review" whenever there is anything in it.** That means
events carrying a recording link that are not yet published — exactly what the
YouTube import creates, and nothing else looks like it, so the list can never
open on the internal calendar by mistake. Each one needs its real date (the
import's starting guess is the video's upload date, which is usually wrong), a
topic, and the **Show this event** tick. The count beside the choice falls as
you work through them. Once it empties, the list opens on the published
programme, or on the choice you last made yourself.

The landing screen lists events, newest first, under one toolbar: **Filter**,
**Clear**, the count, the search box, **+ New event**, **Reports**,
**Refresh** and, at the right end, **Options ▾** (**Clear sort** and **Reset
columns**).

**Filter** opens a panel under the toolbar with one filter, **Show**, which
chooses what you're looking at. Choosing one yourself stops the automatic
switch to Needs review for the rest of your visit, and your choice is kept for
your next visit; the automatic switch is never kept. **Clear** returns to
Shown or scheduled, and the panel's **Show everything** gives All events.

| Setting | What you see |
|---|---|
| **Needs review** | The events described above; the choice names how many wait. |
| **Shown or scheduled** *(default)* | Every event with "Show this event" ticked — Public, Internal, and those waiting for their display time. This is deliberately the default — otherwise the list opens on the internal calendar entries nobody ticked. |
| **Upcoming** | Everything in the future, published or not. |
| **Past** | Everything that has already happened. |
| **All events** | Everything, including internal meetings. Useful for spotting something wrongly published. |

**Search** filters by any column the list shows: title, when, format, status,
the counts, Website or Recording, and the summary, topic and location. **Any
column heading sorts** — click once, click again to reverse.

Columns: **Event · When · Format · Status · Registered · Attended · Show rate ·
Website · Recording**.

Click a row to open it.

---

## Creating an event

**+ New event** opens a form grouped into sections. The fields that carry
behaviour:

| Field | Why it matters |
|---|---|
| **Title** | Required. Also generates the event's web address, which is then **fixed** — later title edits don't move the URL, so links you've already shared keep working. |
| **Summary** | The short blurb under the title on the website calendar. Keep it to a sentence or two. |
| **Format** | **This is what decides whether a Zoom webinar gets created.** *Virtual* and *Hybrid* get one; *In-Person* does not. |
| **Event type** | Editorial category (Online Webinar / In Person Event / Online Course). Doesn't drive anything. |
| **Topic** | Subject category used by the website's recorded-webinar search. Ten choices, shared with nothing else. |
| **Starts / Duration** | Cleveland time. The website shows the time band from these. |
| **Registration closes** | Leave empty and registration closes when the event starts. |
| **Capacity** | Seat cap. **Leave empty (or 0) for unlimited.** Zero does not mean "full". |
| **Location** | Venue, for in-person and hybrid events. |
| **Full description / Syllabus** | Long-form content for the event's own page. Both are **formatted text** — bold, lists, links and headings work, and there is no need to know any HTML. |
| **Show this event** | The one switch that decides whether the event appears **anywhere**. Off by default. |
| **Audience** | **Public**: the public pages and the portal calendar. **Internal**: the portal calendar only. A new event starts Public. |
| **Reach** *(Public only)* | This chapter, All chapters, or Selected chapters. **Other chapters do not show your events yet** — the reach is recorded now so the shared list can use it later. |
| **Chapters** *(Selected chapters only)* | The chapters named. Your own chapter is always included, even if you untick it. |
| **Limit to teams** *(Internal only)* | Only members of these teams see the event on the portal. Empty means everyone who signs in. **This is not private**: anyone who can read events in the CRM can still find it. Keep genuinely confidential meetings off the calendar. |
| **Takes registrations** *(Internal only)* | Gives members a Register button on the portal. Public events always take registrations through the website. |
| **Display from** | The first moment the event may appear, on any page. Empty means as soon as it is ticked. Registration opens at the same moment. |

Saving creates the event. It does **not** show it and does **not** create a
Zoom webinar until you ask.

## Who sees an event, where, and when

Three controls, read in this order:

1. **Show this event** decides *whether*. Unticked, the event is on no page at
   all — not the website, not the portal. Unticking hides it at once.
2. **Audience** decides *where*. Public events are on the website **and** the
   portal calendar; Internal events are on the portal calendar only, to everyone
   who signs in unless you limit them to teams.
3. **Display from** decides *when*. Before that moment the event is on no page,
   whatever its audience, and nobody can register. Use it to prepare an event
   now and announce it later — or to release a recording on a chosen day.

The **Shown** column in the list reads the result back: *Hidden*, *Appears*
with a date, *Public*, *Internal* or *Internal, limited*.

Events created before these controls existed have no audience set. They read
from the tick: a ticked one is Public, an unticked one Internal. The Overview
says so ("not set — read from Show this event"); saving the event writes it.

Two warnings can appear after a save. Neither stops the save:

- **A display time on an unticked event** — it will not appear at that time
  until you tick "Show this event".
- **A display time after the event starts** on an event that has not happened
  yet — nobody will see it or be able to register before it begins. (After the
  event, this is how a recording is released later, and no warning appears.)

**What members see on the portal.** When the portal calendar is switched on
(System Settings → Features → *Events on the portal home page*), every member's
home page has a list of upcoming events down the left side: Internal events (to
their teams, if you limited them) and this chapter's Public webinars, the next
30 days in full and the rest behind one line. Each opens a page of its own.
An Internal event with **Takes registrations** ticked shows a Register button
in the list and on the page; a Public webinar's page points to the website
instead. **The join link of an online Internal event** shows to everyone when
the event takes no registrations, and only to members who have registered when
it does — so tick Takes registrations if you want to know who is coming before
handing out the link.

**Zoom webinars are for Public events only.** An Internal event never gets one,
even from the Zoom button. Instead, when the audience is Internal the form shows
a **Join URL** box under Place & capacity: paste the meeting link members should
join (Google Meet, your own Zoom room, Teams), and the member page shows it as
**Join online** under the rule above. For a Public event the box is not offered
— Zoom owns that link and would write over anything you typed. An event that
already has a webinar keeps it if you change it to Internal.

**An event run by an outside host.** Sometimes a partner runs an online event
that CBM promotes, on their own Zoom or another platform we cannot create in.
On a Public event that is Virtual or Hybrid, the form shows **Hosted by** under
Place & capacity. Choose **Outside host**, and a box labelled **Host's link
(join or registration page)** appears: paste the address the host gave you,
starting with `https://`. Then:

- the event shows on the website once the link is in; until then Event
  Administration lists it as *Awaiting join link*;
- the website's button reads **Register with the host** and opens the host's
  page in a new tab;
- CBM takes no registrations for it, sends no confirmation or follow-up email,
  and records no attendance;
- no CBM Zoom webinar is created. If the event already had one, saving it as
  Outside host cancels that webinar, and keeps the host's link.

You cannot switch an event to Outside host while people are registered for it
with us: the save says how many, so you can cancel their registrations on the
Registrants tab first, or leave it on **CBM Zoom**.

**About the form itself.** It opens as a large window sized to your screen, and
you can drag the **bottom-right corner** to make it whatever size suits you. The
**Save** and **Cancel** buttons are pinned to the bottom and stay put — long
forms scroll under them, so the buttons never disappear off the end. On a wide
monitor the panels fill the width in columns rather than stretching one field
across the screen.

---

## How an online event is hosted

A Virtual or Hybrid event has a **Hosting method**. It sits in the Place &
capacity group of the event form, and each choice has one line under it
saying what it means for attendees.

- **Zoom Webinars**: the application creates the webinar. Each registrant gets
  their own join link in our confirmation email. Only presenters are seen and
  heard.
- **Zoom Meetings**: the application creates a Zoom Meeting set up like a
  webinar. Attendees register with us and each gets their own link. They join
  muted with cameras off, and may unmute. Someone signed in as the chapter's
  Zoom event host starts the meeting. A co-presenter is made co-host inside
  the meeting (Participants → More → Make Co-Host).
- **Other platform**: Teams, Google Meet, or a Zoom account the application
  does not drive. You paste one shared join link. Registrants get it in their
  confirmation, and it never appears on a public page. Attendance is marked by
  hand on the Registrants tab.
- **Outside host**: a partner runs it on their own platform. The Register
  button sends visitors to the host's site, and we take no registrations.

A members-only event can be hosted on Zoom Meetings too. If the event takes
registrations, each member who registers gets their own link. If it takes
none, every member sees one link. On any other choice, members join by the
link you paste.

**The choice to start with.** A new event starts on the default for its
audience, which an administrator sets in System Settings. The default follows
the audience until you pick a method yourself.

**A method that is not set up is still offered.** Its line says "Not set up —
set it up in System Settings", and no Zoom event is created until it is.

**Fixed once anyone has registered.** Changing the method after that is
refused. Cancel the registrations first.

**Before you save.** If the save will create, replace or cancel a Zoom event,
the form names it in words, for example "This creates a Zoom Meeting, not a
webinar". The Save button then reads **Save and go ahead**; click it again to
save. The form also warns, without stopping you, in two cases:

- the event overlaps another Zoom event under the same Zoom user, counting
  from 30 minutes before each start;
- a hybrid event's capacity is above the Zoom Meetings limit.

A fully online Zoom Meetings event above that limit is refused, with the
reason.

**Create / sync Zoom event** on the event screen does the same thing on
demand. Its first click names what it will do, and the second click, within a
minute, does it.

After a Zoom event exists, editing the **title, time, duration or summary**
updates it in Zoom too. Changing something Zoom doesn't care about (capacity,
topic, publishing) deliberately leaves it alone; otherwise Zoom emails every
registrant that "the host updated this event". Zoom's own registrant emails
are off: our confirmation is the only one.

Switching a Virtual event to **In-Person** cancels its Zoom event and tells
registrants, so nobody is left holding a link to a room nobody will host.

### Cancelling an event

An event that will not take place is cancelled here, in one action. The event
form has no Status field; this is the only way to set an event to Cancelled.

1. Open the event and click **Other actions ▾**, then **Cancel event**.
2. The pop-up names the event, its date, how many people are registered and
   how many are waiting, and what will happen. Type a reason if you want one:
   it goes into the email.
3. Click **Cancel the event**. **Keep the event** closes the pop-up and
   changes nothing.

What happens, at once:

- The event is taken off the website and the home page, and stops taking
  registrations.
- Its Zoom event is deleted, **without Zoom's own email**.
- Everyone registered or on the waiting list is sent the `EventCancelled`
  email from the shared mailbox, with your reason in it. Each email is
  recorded in the Registrants tab's **Emails** column as *Event Cancelled*,
  so trying again never sends it twice.

A result pop-up then says what happened to each part, and names any address
the email could not reach (a training address is refused on purpose).
**A cancellation cannot be undone.** To hold the event after all, create a
new one; registrants sign up again. An event that has already started cannot
be cancelled; mark it Held or Not Held. **Other actions ▾** shows only while
the *Cancel an event* switch is on in System Settings.

If the method's Zoom integration isn't set up, the button says so when you
click it. It is never greyed out.

---

## Registrations

### Where they come from

When the website is live, each sign-up creates:

1. a **Contact** in the CRM — matched by email, created as a **Prospect** if new;
2. a **registration record** linked to that Contact and the event;
3. a **Zoom registrant**, so Zoom emails them their join link.

Someone who already exists in the CRM — a client, a mentor, a partner — keeps
the type they already have. Nobody is relabelled "Prospect" for attending a
webinar.

Registering twice with the same address **updates** the existing registration
rather than creating a duplicate.

### The Registrants tab

Everyone signed up for this event, with their status, how they registered, and
minutes attended. The toolbar above the list counts them and has a search
box; **Filter** opens one filter, **Status** (Registered, Waitlisted, Attended,
No-Show, Cancelled), with tick boxes, and **Clear** shows everyone again. The
Status you choose is kept as you move from one event to the next. Per row you
can mark **Attended**, **No-show**, or **Cancel**.

**+ Add registrant** books someone by hand — a phone booking. If you give an
email they get a Contact like any website registrant; without one, the
registration is still recorded.

### Capacity and the waitlist

If an event has a capacity and it's full, further sign-ups are recorded as
**Waitlisted** rather than turned away. A waitlisted person is deliberately
**not** given a Zoom join link, because they don't have a seat.

When someone cancels, the **longest-waiting person is promoted automatically**
and given the seat.

### Cancelling

Registrants can cancel themselves from a link in their email — no login needed.
The link opens a page that names the event and asks *Cancel your registration?*;
nothing changes until they press **Yes, cancel it** (a mail system that opens
links to scan them cannot cancel anyone).
Staff can cancel from the Registrants tab. Either way the seat is freed, the
person is removed from Zoom, and the waitlist moves up.

---

## Check-in (in-person events)

The **Check-in** tab is built for a phone at the door.

- Type any part of a name to find someone.
- Tap **Check in** — the row turns green and shows **Here ✓**.
- **+ Add walk-in** records someone who wasn't registered and marks them
  attended in one step. Give an email and they become a Contact too, so a
  walk-in is a real lead rather than a name on a list.

The tab stays put after each person, so you can work down a queue without
re-clicking.

Attendance you set by hand is marked as manual and will **not** be overwritten
when automatic Zoom attendance arrives.

---

## The event graphic

On the edit form, under **Content**, there is an **Event graphic** control:
press **Choose image…** and pick a file (the name appears beside the buttons),
then press **Upload graphic**, and it becomes the picture the website shows on
the calendar card and the event page.

Why it matters: without one, a card falls back to the **recording's YouTube
thumbnail** — and an upcoming event has no recording yet, so it would have no
picture at all. If you want an upcoming workshop to look like anything, give it
a graphic.

- JPEG, PNG, WebP or GIF, up to 5 MB.
- **Save a new event first.** The graphic attaches to a specific event, so the
  control asks you to save before it can accept an upload.
- **Remove graphic** takes it off; the card then falls back to the YouTube
  thumbnail if there is a recording, or to no image.
- An uploaded graphic always **wins** over the YouTube thumbnail, including for
  past events — so you can replace an unflattering auto-generated video frame
  with a proper card.
- The image is only reachable publicly while the event is **published**.
  Unpublish it and the picture becomes as unreachable as the page, which is the
  same rule that keeps internal calendar entries off the website.

---

## Presenters

Needs **Presenters on events** switched on (System Settings → Features) and a
CRM that has the presenter record type — until both are true the group below
does not appear.

**Who presents an event, and what the event page says about them.** On a saved
event the form has a **Presenters** group under Sponsorship. Type a name or an
email in the search box to find a person the CRM already knows and click them
to add; a mentor is marked **Mentor**. If the person is not in the CRM, **+ New
presenter** takes a first name, last name, email, title and company, and adds
them — the email is what the CRM is checked against, so a presenter whose email
is already on file is reused rather than duplicated, and a new email creates a
contact typed *Presenter*. A new event has no Presenters group until its first
Save.

**What is copied, once.** Adding a mentor copies their public mentor biography,
their mentor title and their profile photo onto *this event's* presenter entry.
Adding anyone else brings their title and company from their contact record and
leaves the biography and photo empty. From then on the entry is the event's own
text: edit it to fit the talk, and nothing you change here touches the person's
contact record or the mentor's profile. **It is never updated from the profile
afterwards**, and there is no re-copy — a mentor who rewrites their profile
biography next month changes nothing on this page, which is deliberate: a past
event's page is the record of what was presented.

**Edit, photo, order, remove.** **Edit** opens the entry in place: title,
company and the biography in the usual rich-text editor, which has no image
button here because the page's readers cannot reach pictures stored in the CRM.
**Choose photo… / Upload photo** replaces the photo *for this event only* — the
way to give a mentor a more current headshot without touching their profile;
**Remove photo** clears it and the page shows their initials instead. **Up** and
**Down** set the order on the page. **Remove** asks once in the row and then
takes the person off the event; their contact record stays.

**Show presenter biographies** is one tick on the event, in the Publishing
group. Ticked, the event page shows each presenter's biography under their
name; unticked, it shows name, title, company and photo only. To hide one
presenter's biography while showing the others, leave theirs empty.

**Where they appear.** On the public event page and the portal's member page,
between the facts and the full description, one card per presenter with photo
or initials, name, "title · company" and the biography when the tick is on.
The calendar card and the portal rail do not list presenters.

## Publishing the recording

After the event, upload the recording to YouTube yourself, then use **Add
recording** and paste the watch link. The app pulls out the video ID and
thumbnail. The event then appears in the website's recorded-webinar library,
searchable by title, summary and topic.

An event that was held online without a join link is shown for its recording
alone. Until the recording is added, Event Administration lists it as
*Awaiting recording* and it is on no page.

Clearing the field removes it from the library.

The app deliberately does **not** upload to YouTube for you — nothing gets
published to the CBM channel without a person deciding to.

---

## The Overview tab

**The whole record, read-only, on one screen** — so you can check an event
without opening the editor.

Five figures at a glance — **Registered · Attended · Show rate · Waitlisted ·
Seats left** — then two columns:

- **Left — the facts.** Every field the editor offers, in the editor's own
  groups and order (Event, Schedule, Place & capacity, Publishing, Zoom), plus
  what the app works out from them: the public page address, whether
  registration is open, and the date as the website shows it. An empty field
  shows a dash rather than disappearing.
- **Right — what the website shows.** The event graphic, then the Summary, the
  Full description and the Syllabus, rendered the way the public page renders
  them. An event with no graphic says so here, and the facts column says what
  the website card falls back to.

Every one of the figures is **worked out fresh each time you look**. None of
them is stored, so none of them can drift out of step with reality.

---

## What is not built yet

Being straight about the current state, so you're not hunting for things that
don't exist:

| Not yet | Meaning |
|---|---|
| **The website still points at the old system** | The public programme page is built and live on production — `/webinars/`, with a page per event — but `clevelandbusinessmentors.org/webinars/` has not been redirected to it yet. Until that one redirect is added, this tool and the public page are separate worlds, and every webinar registrant on the live site is still an invisible lead. **Creating an event through this screen is what gives it a web address**, so create events here rather than in the CRM. |
| **Automatic attendance from Zoom** | Built, but switched **off** and never yet run against the real Zoom account. Attendance is manual for now — the Registrants tab and door check-in. |
| **Follow-up emails sent for real** | The **Follow-up** tab on each event previews and sends the five follow-ups, and every event email has its template in the CRM — but nothing has yet been sent to a real registrant, and sending needs the shared mailbox configured on the deployment. See below. |

---

## Reports

**Reports** on the event list opens two programme-level views for a period.
The period is the **Period** filter, under **Filter** in the toolbar at the top
of the page: Last 30 days, Last 90 days, Last 12 months (where it opens), This
year or Last year, or All time from the panel's **Show everything**. Both
views follow it at once; there is no Run button and no dates to type:

- **Programme totals** — events held, unique attendees, total attendances, how
  many people came more than once, and the repeat rate.
- **Attendee → client conversion** — how many attendees later became clients,
  with the list. It counts someone **only if their engagement was created after
  their first attended event** in the period: an existing client who happens to
  attend a webinar is not a conversion, and counting them would flatter the
  programme.

Both are worked out from the registration records each time you ask, so they can
never drift out of step with the records they count.

### Where attendance shows up elsewhere

- **On a person** — the directory Contact page has an **Events** tab listing
  every event they registered for, with what happened and how long they stayed.
  A past event still saying *Registered* means attendance was never resolved,
  which is worth noticing rather than assuming they didn't come.
- **On a client** — a client engagement in Client Management has an **Events**
  tab showing what that client's people have attended, **one row per event**,
  naming who went. Three colleagues at one webinar is one row: the question it
  answers is whether the client engaged with the programme, not how many seats
  were filled.

---

## Follow-up emails — what's needed before they work

Every event email goes out as the shared **info@** identity from an **email
template** kept in the CRM, so the wording is yours to change at any time,
in the application. There are nine, named exactly:

- **The registrant's confirmation** (switch: *Registration confirmation emails*
  in System Settings): `EventConfirmation` — the ticket, sent when a
  registration lands, with the date and time, the place or the person's own
  Zoom join link, a calendar file and a cancel link; `EventWaitlisted` — when
  the session is full; `EventSeatOffered` — when a cancellation gives a
  waiting person the seat. Zoom's own confirmation emails are switched off,
  so this is the only email a registrant receives. **An online public event
  is not shown and takes no registrations until it has its Zoom webinar**;
  Event Administration lists it as *Awaiting join link* until then.
- **The five follow-ups:** `EventReminder` · `EventRecordingAvailable` ·
  `EventNoShow` · `EventMentorCTA` · `EventSurvey`.
- **The cancellation:** `EventCancelled` — sent to everyone registered or
  waiting when the event is cancelled (*Cancelling an event*, above).

An engineer seeds all nine with plain default wording once (or an
administrator clicks *Create the missing templates* on Feature readiness's
Event hosting card)
(`scripts/seed_event_templates.py`); after that, change them in the
application:

1. In Event Administration, click **Email templates** in the top right corner,
   beside *Signed in as*.
   The template editor opens showing the event emails only. **Show every
   template** lists the rest.
2. Click a template's name. Change its **Subject** and **Body**, attach or
   remove files under **Attachments**, then click **Save**.
3. Click **Preview**, choose a contact, and read the email the CRM fills in
   for that person. Placeholders the CRM could not fill are listed; the
   square-bracket ones are named as filled when the event email is sent.

The nine names cannot be changed and the templates cannot be deleted in the
editor, because the event emails find them by name; the editor says so beside
the name. A picture cannot go in the body, because recipients cannot see it:
attach the file instead. The **Email templates** button shows only while the
*Email template editor* switch is on in System Settings and you belong to a
team that may use it. Who may change or delete which template is decided by
your CRM role; a refusal names the missing permission.

In the wording, EspoCRM's own placeholders work as usual (one pair of curly
brackets, such as `{Contact.firstName}`), and these are filled by the
application, written in **square brackets**: `[[firstName]]`,
`[[eventName]]`, `[[when]]`, `[[where]]`, `[[joinBlock]]` (a ready "Join
online" line, empty when there is no link), `[[joinUrl]]`, `[[cancelUrl]]`,
`[[eventUrl]]`, `[[recordingUrl]]`, `[[orgName]]` and `[[orgAbbr]]` (the
chapter's name and its short form, which every other template may use too),
and in `EventCancelled` only `[[cancelReason]]` (the reason typed when cancelling, or empty). **Never write them in
double curly brackets** (`{{eventName}}`): EspoCRM 10 treats that as its own
syntax and erases it, so the email goes out with no date, join link or cancel
link. The editor refuses to save a template written that way and names the
square-bracket form of each placeholder. The Event hosting card on Feature readiness flags a template written
that way and offers **Rewrite the placeholders**. Until a template exists,
that send refuses and names the missing template — it will never improvise an
email in CBM's name.

Two rules worth knowing when they do go live:

- **Nobody gets the same email twice.** Each send is recorded on the
  registration, so retries, reruns and second clicks cannot produce a duplicate.
- **Cancelled registrants get nothing**, and the two marketing-flavoured sends
  (mentor call-to-action, survey) go only to people who opted in. The reminder,
  recording and no-show emails are about something the person signed up for, so
  they don't need an opt-in.

---

## Frequently asked

**I created an event but it isn't on the website.**
Check four things: "Show this event" is ticked; the **Audience** is Public;
**Display from** is empty or already past; and the website has been switched
over (see above). The **Shown** column tells you the first three at a glance.

**Why is an internal team meeting in this list?**
Because `CEvent` is CBM's calendar entity as well. Use the **Show** filter —
"Shown or scheduled" hides the unticked ones. If one is wrongly shown, open it
and untick the box.

**Someone registered twice — do I need to delete one?**
No. A repeat sign-up updates the existing registration; you'll only ever have one
per person per event.

**Can I delete an event or a registration?**
No, by design. Events are **Cancelled** and registrations are **Cancelled** —
nothing is destroyed, so the history stays honest.

**The Zoom button did nothing.**
It will have shown a message saying why. Most likely the event's Zoom
integration isn't set up yet, the event is In-Person, or it is hosted on
another platform. The first click only names what it will do; click again to
go ahead.

**Someone turned up who never registered.**
**+ Add walk-in** on the Check-in tab. They're recorded as an attendee and, if
you have their email, become a Contact.

## Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.9 | 01-01-27 12:58 | Claude (Claude Code, helper 179-review-email-templates) | `[[orgName]]` and `[[orgAbbr]]` are filled in every template, not only the event emails (#179). |
| 1.8 | 12-22-26 15:05 | Claude (Claude Code) | A held online event with no join link: shown once it has a recording, listed as *Awaiting recording* until then (#160). |
| 1.7 | 12-14-26 21:39 | Claude (Claude Code) | The event list, the Registrants tab and Reports on the grid standard (v0.474.0): one toolbar with Filter and its panel; Show is a filter that opens on Shown or scheduled, with Needs review for the visit; Registrants' Status filter; Reports' Period filter in place of typed dates and Run. |
| 1.6 | 12-09-26 12:29 | Claude (Claude Code) | *Cancelling an event*: the new action replaces setting Cancelled in the CRM (v0.422.0, `prds/events/event-cancellation-plan.md` phase 2); the ninth template, `EventCancelled`, and `[[cancelReason]]`. |
| 1.5 | 12-08-26 02:30 | Claude (Claude Code) | *Follow-up emails*: the templates are changed in the application's template editor (the *Email templates* button), not in the CRM (`prds/email-template-editor-plan.md` phase 2, v0.410.0). |
| 1.4 | 12-07-26 13:50 | Claude (Claude Code) | The application's placeholders are written `[[eventName]]`; double curly brackets are erased by EspoCRM 10 (v0.403.2). |
| 1.3 | 12-06-26 21:42 | Claude (Claude Code) | Cancelling: the email's link opens a page that asks before it cancels (v0.401.2). |
| 1.2 | 11-17-26 12:25 | Claude (Claude Code) | The Zoom cancellation by Status corrected: the form has no Status field; In-Person cancels, and a CRM-side Cancelled reaches Zoom at the next save. |
| 1.1 | 11-17-26 11:55 | Claude (Claude Code) | "Getting a Zoom webinar" replaced by "How an online event is hosted": the four hosting methods, the defaults, the not-set-up reason, the check before saving (event hosting plan step 5, v0.342.0). Revision block added. |
| 1.0 | — | — | The guide as it stood before this change log. |
