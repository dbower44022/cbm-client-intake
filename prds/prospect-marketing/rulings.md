# Prospect Marketing — rulings

Last Updated: 12-31-26 16:17 · Revision 1.61 — change log at the end.

**This file is the binding record of the arc.** It holds, word for word,
every decision Doug has made about prospect marketing and the Campaign
Management application: rulings 1–8 (2026-08-11), rulings 9–27
(2026-10-13/14) and requirements CM-1 to CM-11 (10-14-26), with the two
tables the rulings refer to. Nothing else is in it — no proposals, no
working positions, no strawmen. Those are in `history/` with the discussion
that produced them, and the build plan (`build-plan.md`) cites them where
it drafts on one.

**How this file changes.** Only by appending: a new ruling takes the next
number (28 onward) with its date; a changed ruling is a new ruling naming
the one it changes, and the old text stays. When Doug answers a question in
the build plan's § 9, the answer is written here as a ruling and the
question is marked answered there. The text of a ruling is never edited
after it is recorded. The copies were extracted from
`history/prospect-marketing-plan.md` v0.6 on 10-14-26, unchanged except
that the first heading was brought to the same level as the others.

---

## Rulings

### Doug's rulings (2026-08-11)

1. **An external process filters the raw pool.** Only the top **100–500 per
   month**, already judged high quality, enter this process. The app does not
   score or qualify prospects — it receives a filtered list.
2. **Vendor is Lob or PostGrid**; pricing between them is a wash.
3. **Each postcard carries a customized QR code identifying the prospect.**
   Scanning opens a personalized page so the recipient corrects rather than
   types.
4. **The landing page is a custom intake form** that displays what CBM already
   holds and asks the recipient to correct/update their business and contact
   information.
5. **It then offers two buttons — Info Request and Request a Mentor** — which
   send the recipient to the *standard* intake form, **passing the prospect id**
   so the form can retrieve everything already known and minimize data entry.
6. **From there the workflow is identical to today.** The only difference is the
   tracked source: **`"State New Business Filing-Postcard"`** instead of
   `"CBM Website"`.
7. **Single source of truth is a hard requirement.** Doug is hesitant to store
   prospects in a separate app-side store, because other lead sources will
   arrive and should not fragment.
8. **Contact/Company pollution is given equal weight** to ruling 7 — it is a real
   cost, not an objection to be argued away.

### Doug's rulings (2026-10-13 and 2026-10-14)

Numbered from 9 to follow the eight rulings of 2026-08-11. Where a ruling
changes an earlier one, the earlier one is named.

9. **SMS consent is added now, not deferred.** Its own tick beside the
   existing marketing opt-in on the person, because the law treats a text
   differently from an email. Captured wherever the marketing opt-in is
   captured today (the intake forms, event registration) plus the postcard
   landing page, each with wording that names texts. A text campaign selects
   on phone held plus SMS consent given. (10-14-26)
10. **Qualified means verified fit only** — a running company, in the service
    area, in a segment the chapter mentors, not already a client or contact.
    **Active Prospect is membership in a running campaign, not a rung** a
    company climbs to. The eight names and three bands of the 2026-09-02
    diagram stand; the meaning of two of the top three rungs changes.
    (10-14-26)
11. **A state filing enters at Qualified on the outside filter's verdict**
    (ruling 1), with the record showing what cleared it and when. No second
    fit check inside the process. (10-14-26)
12. **The already-known check runs at import**, matched conservatively on
    company name plus address, close to exact. A match is not a prospect: it
    leaves by the **Already known** side exit. The rule errs toward mailing a
    card to an existing client (noticeable, one card) over silently dropping a
    real prospect (never seen). (10-14-26)
13. **A postcard run waits for Marketing Admin Team sign-off** — the run
    assembles its list, shows the piece count and the estimated cost, and
    mails nothing until signed. (10-14-26)
14. **One postcard per company.** Any follow-up sequence waits for a measured
    response rate from the first campaigns. The six-month re-mail suppression
    is moot until a second-card campaign exists. (10-14-26)
15. **An undeliverable return marks the address dead and leaves the company
    Qualified**, selectable again the day a better address arrives from any
    source; fed back automatically from the mail vendor. Reports count these
    separately from the silent ones. (10-14-26)
16. **A scan of the postcard's code alone moves the company to Lead** — the
    company's first own action, the handoff from Prospect Marketing to Lead
    Marketing. Corrections, an added email or phone and the consent ticks on
    the landing page change what the chapter holds and may do, never the rung.
    **The landing page shows only what is printed on the card** (business name
    and mailing address); it never echoes an email, phone or person's name the
    chapter may already hold — the 2026-08-17 harvester ruling, now reconciled.
    (10-14-26)
17. **An information request lands on Warm Lead**, whose wording widens from
    "registered for at least one service" to **"asked the chapter for
    something and gave their details to get it."** Inbound info@ email is the
    same case. The owed reply is Submission Admin's response status, not a
    funnel matter. **Request a Mentor** goes straight to Candidate through the
    intake form; jumps are normal and the entry rung is recorded. (10-14-26)
18. **A purchased or partner-supplied list row enters at Unverified and
    reaches Qualified by a staff review**, with who cleared it and when on the
    record. The already-known check runs at import as for filings. (10-14-26)
19. **A company holding an email with no marketing opt-in goes to the postcard
    campaign**; the email stays unused until consent is given. No cold-email
    sending path; the Constant Contact opted-in-only rule stands. (10-14-26)
20. **A phone number makes a company selectable by a call campaign.** Each
    call is a touch recorded by the caller with one of three outcomes: no
    answer is a touch only; interest moves the company to Lead; a clear no
    leaves by **Declined**. (10-14-26)
21. **Storage model — Doug's design, which replaces the `CProspect`-as-funnel
    proposal above and an earlier same-day ruling for one prospect record with
    a business half and a person half.** A **prospect record is a quarantine**
    for a business or person the chapter cannot yet uniquely identify. It
    carries the rung, the entry rung, who or what qualified it, the side exit
    and every touch made while it is a prospect. **A web domain promotes the
    business to a Company typed Prospect; an email promotes the person to a
    Contact typed Prospect.** The promoted record links back to the prospect
    record, which stays as the history. The Prospect type is replaced by
    Client, Partner, Funder or a later type when a relationship begins — the
    one sanctioned relabel (today no form ever rewrites a type). **"Do we know
    them" is one search** of Companies or Contacts; a prospect record is by
    definition not uniquely identifiable, so the import check is the only
    place it is searched, automatically and conservatively. Under this rule
    almost every filing stays a prospect record through the whole postcard
    campaign, and a Company is created per *response*, not per card — so the
    Company-pollution cost (ruling 8) does not arise. (10-14-26)
22. **A relationship always creates a Company and a Contact, website or not,
    exactly as today.** The domain-or-email identity rule governs only the
    marketing stage. The application therefore never meets a prospect record
    where it expects a Company (about thirty read sites across eight packages,
    plus the CRM's own layouts and the Drive folder scheme, all assume one).
    (10-14-26)
23. **No single-entry partner referral.** A partner who supplies names
    supplies a file, handled by a specialised import; that import is not
    built now. A partner-supplied list enters under ruling 18. (10-14-26)
24. **Mentor, client and walk-up referrals enter only through the existing
    doors** (the website forms, the webinar page); the form's "how did you
    hear" answer records the referral. The conversation itself is never a
    touch. (10-14-26)
25. **A dormant or former client stays a Client and never re-enters the
    funnel.** Re-marketing is a campaign selection rule over existing client
    records (engagement closed longer than a set period, opt-in present); a
    response is a new engagement through the intake form as today. (10-14-26)
26. **Two tracking fields, and ruling 6 is refined.** **Source** stays what it
    is today — what the person says on any form — and is never written by a
    door. **Campaign** is a new entity created by marketing users; each
    campaign owns one or more links; a link opens one of the standard intake
    forms carrying the campaign's id, and the records the form creates carry
    it. The postcard is a campaign whose link rides in the QR code; "State New
    Business Filing-Postcard" is a campaign's name, not a source value.
    Precedent: the partner intake link (v0.255.0) already rides a hidden
    field, the captured payload and a delivery-time write. (10-14-26)
27. **The campaign id lands on the relationship record every time** (the
    engagement, the information request, the event registration, the partner
    or funder profile) **and on the Contact and Company only when that
    submission created them**, so a person who arrives through two campaigns
    over the years keeps both. (10-14-26)

### Doug's rulings (10-14-26, on the build plan's § 9 questions)

Answered in one reply at 22:41 on 10-14-26: "your recommendation, except
for #3 [question 8] — we need to support multiple partner referrals to a
single engagement." Each is recorded as the ruling it is; the build plan
marks the question answered.

28. **Custom entities, not EspoCRM's own Lead and Campaign** (build plan
    question 1). `CProspect`, `COutreachCampaign` and `COutreachTouch` are
    built as custom entities; the native marketing module stays hidden and
    the native `campaign` link on Contact and Account stays unused.
    (10-14-26)
29. **Rung 1 is stored as `Unverified`** (question 3). `Unqualified` remains
    the fit-failure side exit only. (10-14-26)
30. **An engagement supports multiple referring partners** (question 8 —
    the recommendation of a single partner was declined). A client who
    arrives through a campaign naming several partners is credited to every
    one of them. The build plan says how the single referring partner of
    v0.255.0 and the many-partner link coexist. (10-14-26)
31. **Campaign links live in the application's own database** (question 9),
    not as a fourth CRM entity; the resolve route never calls the CRM.
    (10-14-26)

### Doug's ruling (10-15-26, on the CRM handoff's one open name)

`coutreach-entities-crm-handoff.md` § 0 item (a) put one name to Doug: build
plan § 1.5 gave `COutreachCampaign.partnerProfiles` to two links. Doug's
reply at 00:01 on 10-15-26: "1" — the drafted name.

32. **The reverse of `CPartnerProfile.outreachCampaign` on the campaign is
    `attributedPartnerProfiles`** (the handoff's drafted name, option 1).
    `partnerProfiles` stays the CM-2 many-to-many to the partners a
    campaign names; the funder-side reverse `sponsorProfiles` is unchanged.
    (10-15-26)

### Doug's ruling (10-15-26, at the start of the Phase 1 build session)

The CRM handoff's item (i) left one decision to the build: whose credential
makes the Company and Contact writes, and the already-known reads, when an
import row carries a website or an email. Put as option A (the intake API
client, the quick-add precedent) against option B (Company create and read
plus Contact edit on the Marketing Admin Role). Doug's reply at 02:15: "a".

33. **The import's already-known reads, Company and Contact creates and
    null-fills run under the intake API client** (option A). The
    marketing user's team seat gates the screen; the action log and the
    batch field record who ran the import; Created By on those records is
    the API user, as on every intake-created record. The prospect records
    themselves are created as the signed-in user. No role change. The
    Marketing Admin Role's Contact edit stays *no* (the presenters ruling
    of 10-08-26). Every later import door inherits this shape. (10-15-26)

### Doug's ruling (10-17-26, at the start of the Phase 2 build session)

Build plan § 9 question 7, put as a consequential decision: option A, the
information request door creates its company typed `Prospect` with
`cClientStatus` untouched, against option B, today's `Client` with
`cClientStatus=Prospect`. Doug's reply at 01:53: "A".

34. **The information request door creates a new company typed `Prospect`**
    (option A), `cClientStatus` untouched, so the relabel at conversion
    (ruling 21, § 1.9) is one rule for every door. A company the CRM already
    knows is left with the types it has — the door appends nothing to it.
    The write feature-detects the `Prospect` option on `cCompanyType` and
    falls back to today's shape until a CRM has it (production until its
    Sunday slot). Companies the door created before are relabelled by a
    one-time, dry-run-first script that Doug runs. (10-17-26)

### Doug's ruling (10-17-26, on the Phase 2 live pass)

Step B8 found two fields labelled *Campaign* on Contact and Company: the
native `campaign` link to EspoCRM's own `Campaign` entity, and ours. Doug:
"It is terrible design practice to have two fields with the same name. We
either need to rename ours, or remove the existing, but we cannot leave two
fields with the same name." Removal is impossible (a system link), and a
custom field never takes a built-in field's name. Doug's reply at 22:48:
"rename ours".

35. **In the CRM our entity and its links are labelled "Outreach Campaign"**
    — the entity, its plural, and the link and field on the eight records
    that carry it. The application's own screens keep the word "Campaign"
    (CM-11); the application has no native field to collide with. Labels
    only — no stored name changes. Every CRM, by
    `scripts/relabel_outreach_campaign.py`. (10-17-26)

### Doug's ruling (10-18-26, at the start of the Phase 3 build session)

Build plan § 9 question 6, put as a consequential decision: option A, the
campaign's teams decide and each caller acts as themself; option B, the
same teams but the application reads and writes under the org-wide API key;
option C, a fixed Marketing Admin Team gate. Doug's reply at 00:12: "a".

36. **Callers are the members of the teams named on the campaign, and each
    caller acts as themself** (option A). The campaign's `teams` field is
    read live on every request; its default is the Marketing Admin Team;
    naming the Mentor Team opens the call screen to mentors with no second
    gate; an administrator always passes. When the campaign names callers,
    each caller sees only their own rows, else the whole list (§ 3.4). The
    call list reads and the outcome writes run as the signed-in user, so the
    CRM records the caller. The Mentor Role gains `COutreachTouch` read and
    edit and `CProspect` read on every CRM, merge-only, by
    `scripts/migrate_outreach_roles.py` — Doug runs its `--apply`.
    (10-18-26)

### Doug's ruling (10-18-26, on the Phase 2 live pass's rung finding)

The pass found the information request door writing `cFunnelStage = Warm
Lead` on Pia Phase, a Contact already typed Client. Put as a consequential
decision: option A, skip the rung on a record already holding a
relationship type; option B, leave it and filter in reports. Doug's reply at
00:13: "a".

37. **A door's rung evidence never lands on a record that already holds a
    relationship type** (option A). The information request and registration
    doors leave `cFunnelStage` untouched on a matched Contact whose
    `cContactType` holds Client, Partner, Sponsor or Mentor, and on a
    promoted Company whose `cCompanyType` holds Client, Partner or Sponsor.
    A record typed only Prospect, or untyped, still advances. The ladder is
    for prospects; a client's rung is read from the engagement (§ 1.8). A
    rung already written that way is left alone. (10-18-26)

### Doug's ruling (10-18-26, at the start of the Phase 4 build session)

Build plan § 9 question 11, put as a consequential decision: option A, the
SMS kind builds, signs off and exports its list and staff send from their
own tool; option B, the application sends through a texting service. Doug's
reply at 01:53: "b" — against the recommendation.

38. **The application sends a text-message campaign itself** (option B),
    through a texting service, at sign-off, as the postcard run hands its
    pieces to the mail vendor. The selection stays ruling 9's: a Contact with
    `cSmsOptIn` true, a phone, not opted out. Sending makes the chapter the
    sender in law, so an opt-out reply (STOP) is honoured at once and written
    back to the Contact, and the vendor account, its sender number and the
    carrier registration a United States sender needs are prerequisites
    before the first real text. (10-18-26)

### Doug's ruling (10-18-26, on where the text's wording lives)

Ruling 38 needs a place for the message itself; the campaign carried none.
Put as a consequential decision: option A, a new text field on the campaign
in the CRM; option B, the application's own database beside the links
(ruling 31). Doug's reply at 01:58: "a".

39. **A text-message campaign's wording is a field on the campaign in the
    CRM** (option A): `COutreachCampaign.smsMessage`, plain text, written on
    the campaign's form in Campaign Management and frozen at sign-off. It is
    campaign content, and the CRM is the system of record; it travels to
    every CRM as one field (`scripts/plans/coutreach-sms-message.json`).
    Decided with it, unless Doug says otherwise: Twilio as the texting
    service behind a dry-run client that is the default; a STOP reply sets
    the Contact's `cSmsOptIn` false; sends only between 9:00 and 20:00
    chapter time; an interrupted send is flagged for review, never resent
    by itself. (10-18-26)

### Doug's ruling (10-18-26, on the Phase 4 pass's finding)

The pass (step B2) found the campaign card's ticks snapping back after
*Build the list*: the eight campaign fields the application writes had been
built Read-only, which EspoCRM enforces as a restriction on every writer, so
none had ever stored. Put as a consequential decision: option A, clear
Read-only and keep staff off by field-level rule; option B, clear it only;
option C, store them in the application's database. Doug's reply at 11:05:
"a".

40. **The fields the application writes on a campaign are not Read-only in
    the CRM; staff are kept off them by field-level rule** (option A). The
    eight — the rule and its summary, the signed-off count and cost, who
    signed off and when, the run's start and finish — are written by the
    application under the org-wide API key; the Marketing Admin Role reads
    them and cannot edit them. Never build a field the application writes as
    Read-only. (10-18-26)

### Doug's rulings (10-18-26, evening — the lead model)

Made in a Cowork session writing an executive overview of the arc for
the chapter's leadership. Doug found the arc's names unfamiliar ("prospect
record", "door") and asked for the names other CRMs and common practice
use. The research (EspoCRM's own Lead, Microsoft Dynamics 365, Salesforce,
HubSpot's lifecycle stages; sources in the overview) found the raw record
is called a **Lead** almost everywhere, is **qualified** or
**disqualified**, and is **converted** into a company and a contact; and
that common usage puts the lead *before* the prospect, the reverse of this
arc. Doug then ruled in four replies. Rulings 41 and 42 are his words; 43
and 44 were put as consequential decisions.

41. **Every record entered from an outside source is a Lead, and "door"
    is retired.** Doug: "I think we should use Unqualified Lead to define
    raw information brought in from outside regardless of the 'Lead
    Source'. I think we need to get rid of the term Door too." And in the
    next reply: "Any new record entered into the system from an outside
    source is named a 'Lead'." This renames the prospect record of ruling
    21 (the stored entity `CProspect` is unchanged by this ruling). Where a
    lead came from is its **Lead Source**. (10-18-26)
42. **A lead is Unqualified, Qualified or Disqualified; contact makes it a
    Prospect.** Doug, word for word: "If we do not have a concrete
    understanding if the lead is a real company or person that may
    eventually be interested in our services it has a status of
    'Unqualified' and it needs further information to become qualified. A
    company without an website or a contact without a email can never be
    'Qualified'. A lead that has an email or website is still not
    qualified if we do not understand if they may some day be a client. If
    we know that they will NEVER be a client/partner/funder then they
    become a disqualified lead. If we find out they may be a
    client/partner/funder but we have not contacted them, or they have not
    responded to a marketing outreach, they become a qualified lead. Once
    we have some contact, they can become a prospect." This changes
    rulings 10 and 11 (a state filing no longer enters Qualified on the
    outside filter's verdict: without a website or email it is
    Unqualified), 18 (a list row enters Unqualified, not Unverified) and 29
    (rung 1 is Unqualified; the fit-failure side exit is Disqualified).
    (10-18-26)
43. **A Company or Contact is created only at first contact.** Put as a
    consequential decision: option 1, the lead holds everything until
    first contact, when the Company and/or Contact is created typed
    Prospect and the lead is marked converted; option 2, the Company
    and/or Contact is created when the lead is qualified and retyped
    Prospect at first contact. Doug's reply: "1". This changes ruling 21's
    promotion rule (a web domain or an email no longer creates a Company or
    Contact by itself) and ruling 33 (the import creates no Company or
    Contact). (10-18-26)
44. **A campaign may select Unqualified leads.** Put as a consequential
    decision: option 1, postcards and calls may select Unqualified leads,
    a response that brings a website or email converts the lead straight to
    a Prospect, and a lead that never responds stays Unqualified until the
    Stale sweep; option 2, only Qualified leads are selectable; option 3,
    the outside filter's screening counts as qualification. Doug's reply:
    "1". Ruling 42's rule that a lead without a website or email is never
    Qualified stands whole. (10-18-26)

### Doug's ruling (10-19-26, on build plan § 9 question 13)

Put as a consequential decision in a Claude Code session: option A, change
the stored option values on `CProspect`, Contact and Account and move the
existing records with a dry-run-first script; option B, relabel the options
in the CRM and keep `Unverified`, `Lead`, `Warm Lead` and `Already known` as
stored values. Doug's reply at 01:09: "a".

45. **The rework changes the stored values, not only the labels**
    (option A). The CRM, the code, the screens and the documents carry one
    word per stage. Existing records are moved by a one-time script that
    reports before it writes, applied on crm-test first, then production
    at a Sunday slot, then Boston with its release; each CRM's records are
    counted before the script runs. (10-19-26)

### Doug's ruling (10-19-26, on build plan § 9 question 14)

Put as a consequential decision in the same session: option A, the
Responses tab shows Responded, Converted (leads that became Prospects) and
Became a client, partner or funder, and documents call ruling 22's event "a
relationship begins"; option B, Converted keeps its old meaning and the
lead-to-Prospect step takes another word. Doug's reply at 01:20: "a".

46. **"Converted" means a lead became a Prospect; a campaign's win is
    "became a client, partner or funder"** (option A). The Responses tab
    and the campaign dashboard show three counts: Responded, Converted and
    Became a client, partner or funder. The third is computed as Converted
    is today (a relationship record carries the campaign). Documents call
    ruling 22's event "a relationship begins"; ruling 22 stands as
    recorded. (10-19-26)

### Doug's ruling (10-19-26, on build plan § 9 question 15)

Put as a consequential decision in the same session: option A, a call
marked Interested converts the lead only when the caller records an email
or a website; option B, Interested converts on its own and creates a
phone-only Company or Contact. Doug's reply at 01:21: "a".

47. **A call marked Interested converts the lead only with an email or a
    website** (option A). Choosing Interested asks the caller for an email
    and a website; either one converts the lead (Company and/or Contact
    typed Prospect, the lead Converted). With neither, Interested is
    recorded on the call, the lead stays a lead and the screen says why,
    and *Call again* is offered as for No answer. A typed email is matched
    as on the public forms, so a known email reuses its Contact. This
    applies ruling 44's "a response that brings a website or email
    converts the lead". (10-19-26)

### Doug's ruling (10-19-26, on build plan § 9 question 16)

Put as a consequential decision in the same session, with the
recommendation changed from the build plan's because ruling 41 reads "Any
new record entered into the system from an outside source is named a
'Lead'": option A, a public-form arrival creates the Prospect directly and
no lead; option B, every public form that creates a new Company or Contact
also creates a lead, marked Converted at once, its Lead Source the form.
Doug's reply at 01:22: "b".

48. **Every new record from a public form has a lead behind it**
    (option B). A public form that creates a new Company or Contact also
    creates a lead, Converted at once, with the form as its Lead Source, so
    Lead Source answers "where did they come from" for every record. A
    repeat submitter whose record already exists gets no new lead. The
    lead is written retry-safe with the rest of the delivery and never
    loses the submission. A client, partner or funder form converts its
    lead straight to the relationship. Drafted, not ruled: the staff
    screens that create records are not an outside source and create no
    lead. (10-19-26)

### Doug's ruling (10-19-26, at the start of the lead-model CRM handoff session)

Put as a consequential decision: option A, a lead's status lives in the
existing `CProspect.funnelStage` field with new options and the label
"Lead status"; option B, a new field `leadStatus` holds it and
`funnelStage` / `entryStage` on the lead stop being used, their removal
proposed in the handoff for Doug to approve. crm-test held no `CProspect`
records when this was put. Doug's reply at 10:44: "b".

49. **A lead's status is a new field, `leadStatus`** (option B): an enum of
    Unqualified · Qualified · Disqualified · Converted, default Unqualified,
    with a `leadStatusChangedAt` stamp, not Read-only (ruling 40). The
    lead's `funnelStage` and `entryStage` stop being used; their removal is
    proposed in the handoff, never done without Doug's approval. (10-19-26)

### Doug's ruling (10-19-26, on build plan § 7a.2's drafts)

Put as a consequential decision in the same session: option A, approve the
four drafts the CRM handoff builds on as written; option B, change one or
more. Doug's reply at 10:49: "a".

50. **The four § 7a.2 drafts are approved as written** (option A):
    a Company's or Contact's stages after first contact are **Prospect ·
    Engaged · Opportunity** (Engaged replaces Warm Lead, ruling 17's
    meaning); the reasons a lead stops being worked are **Duplicate · Do
    Not Contact · Declined · Stale** (Duplicate replaces Already known;
    Disqualified is a status, not a reason); the lead entity's CRM label is
    **Outreach Lead** and the screens say **Lead**; **Lead Source** is a
    field on the lead only, and the Contact's Source (ruling 26) is
    untouched. The draft "a scan alone does not convert" is left for the
    code session. (10-19-26)

### Doug's ruling (10-19-26, at the start of the lead-model code session)

Put as a consequential decision: option A, a postcard scan is recorded on
the touch and the lead (`firstScannedAt`, `scanCount`, outcome Scanned)
and changes no status; option B, a scan makes an Unqualified lead
Qualified. Doug's reply at 11:10: "a".

51. **A scan alone changes no status** (option A). The scan is recorded
    on the touch and the lead and moves nothing: the lead stays
    Unqualified or Qualified, and a converted lead's Company stays at
    Prospect. This changes ruling 16's "a scan of the postcard's code alone
    moves the company to Lead"; its rule that the landing page shows only
    what is printed on the card stands. (10-19-26)

### Doug's ruling (10-19-26, on converting a business lead with an email only)

Put as a consequential decision in the same session: option A, conversion
creates the Company from a business lead (its name and mailing address,
matched by name and postal code, a given website checked as the public
forms check it) plus the Contact for the email, linked to it; option B,
an email creates only a Contact and the Company waits for a website.
Doug's reply at 11:13: "a".

52. **A business lead converts to a Company and its Contact** (option A).
    When a business lead converts — a landing-page response, a call marked
    Interested, or a public form carrying the lead's id — the Company is
    created from the lead even without a website, and the Contact for the
    email is linked to it. A person lead with no business name converts to
    a Contact only. This changes ruling 21's rule that only a web domain
    creates a Company. (10-19-26)

### Doug's ruling (10-19-26, on how a state filing enters)

Put as a consequential decision in the same session, because ruling 42's
note and build plan § 7a.3 read differently: option A, a state-filing row
carrying a website or an email enters Qualified on the outside filter's
verdict (ruling 11), and every other row enters Unqualified; option B,
every row enters Unqualified. Doug's reply at 11:20: "a".

53. **A state filing with a website or an email enters Qualified**
    (option A), with the outside filter recorded as Qualified by and the
    time as Qualified at (ruling 11). A filing row with neither, and every
    list or partner-file row, enters Unqualified (rulings 18, 42). The
    import creates no Company or Contact (ruling 43). (10-19-26)

### Doug's ruling (10-19-26, on the lead model's live pass)

Doug reported that Mark Marketing had no Companies in the crm-test CRM. The
Marketing Admin Role holds no Company grant, and production's 08-31 role
standard has none either. Put as a consequential decision: option A, grant
the role read-only access to all Companies; option B, leave it. Doug's reply
at 12:23: "a".

54. **The Marketing Admin Team reads every Company, read only** (option A).
    The Marketing Admin Role gains Account read *all*, with create, edit,
    delete and stream left at no; the application keeps making and editing
    Companies under its own account (ruling 33). Applied through
    `scripts/migrate_outreach_roles.py` on crm-test first, then production
    at a Sunday slot and Boston with its release; the role standard is
    updated to match. (10-19-26)
55. **Social media is one campaign kind with a Platform field** (option A,
    build plan § 9 question 10). Kind says how a campaign runs; the platform
    (Meta, YouTube, LinkedIn, Instagram, X, Other) is its own field, shown
    only for a Social media campaign. A new platform is one new option on
    that field. Confirms what Phase 1 built; nothing changes. (10-20-26)
56. **The lead screens stay inside the Campaign Management tile** (option A,
    build plan § 9 question 12): Campaigns, Leads, Review, Calls and Imports
    on one page's top bar, one tile, one team. Doug added in the same
    answer: "we need to dramatically improve the 'Leads' and 'Review' grids
    to handle a large number of records, and provide better searching and
    qualifying" — a requirement being gathered, build plan § 7b. (10-20-26)
57. **A campaign names its funders, like its partners** (option A). A
    many-to-many link from the campaign to the funder profile, a *Funders*
    picker beside *Partners* on the campaign form, and a Campaigns tab on
    every funder record with the partner tab's counts (CM-5's twin, under
    Doug's rule that Partner and Funder Management never differ). Funders
    get no credit on the records a campaign brings in — CM-4 stays
    partner-only. A CRM link on every CRM: crm-test first, production at
    the Sunday slot, Boston with its release. (10-20-26)

### Doug's ruling (10-20-26, on who a campaign may target)

Doug asked whether comparable products send a campaign to their whole
database or to a defined list. Research (HubSpot, Salesforce, EspoCRM,
Mailchimp) found every one targets a defined audience — a static list, a
saved filter, or both. Doug's reply at 15:00: "The first decision is that
campaigns may be targeted as leads, clients, partners, funders, contacts or
any combination of all them."

58. **A campaign may target leads, clients, partners, funders, contacts, or
    any combination of them.** A campaign's audience is no longer leads
    alone. Extends ruling 25 (re-marketing over client records) to every
    record type named; how the audience is narrowed within each type, and
    how it is fixed at sign-off, are decisions still to come. (10-20-26)

### Doug's ruling (10-20-26, on which people on a record a campaign reaches)

Put as a consequential decision: when a campaign targets a client, partner
or funder, option A, the primary contact only; option B, every contact on
the record; option C, the primary contact by default, with a per-campaign
switch for every contact. Doug's reply at 15:08: "c".

59. **A campaign reaches the record's primary contact, unless staff tick
    "Include every contact on the record"** (option C). The switch is per
    campaign, and the audience count before sign-off reflects it. Approved
    with it, as presented: consent still applies person by person (ruling
    19 for email, ruling 9 for texts); a postcard goes to the
    organisation's mailing address and is outside this ruling; one address
    reaches one person, the first contact holding it; "primary" is the link
    the record already holds (the engagement's primary contact, the
    partner's or funder's "Make primary" contact); a record with no primary
    contact is skipped and counted on the sign-off screen, never guessed.
    (10-20-26)

### Doug's ruling (10-20-26, on what "contacts" means as a campaign target)

Put as a consequential decision, with the crm-test CRM's Contact type list
read live (Client, Mentor, Partner, Administrator, Presenter, Donor,
Member, Prospect, Sponsor, or none): option A, every Contact in the CRM;
option B, a contact-type picker; option C, every Contact belonging to none
of the other four targets. Doug's reply at 15:13: "b".

60. **A campaign targeting contacts names the contact types it reaches**
    (option B). Staff tick types from the CRM's live type list, plus "No
    type" for an untyped Contact; nothing is ticked by default. Approved
    with it, as presented: a Contact chosen as itself is its own recipient
    (ruling 59's primary-contact rule does not apply); a person reached
    through two targets receives one message; a ticked Mentor, Member or
    Administrator is addressed at their `cbmEmail` only, or skipped
    without one; consent still applies person by person (rulings 9 and
    19). (10-20-26)

### Doug's rulings (10-20-26, on static and dynamic lists)

Doug set the order: "The first question we need to ask is if the list is
dynamic or static. I think that we want to support both." Research found
two ways products build a static list: filters frozen once at creation
(HubSpot's snapshot list) and accumulating search results with "Add to"
(Salesforce campaign members, EspoCRM target lists). Doug added that
accumulating means several queries ("All records in the area code" then
"add all records with industry type = ..."); each Add widens the list, so
narrowing needs a "Keep only matching" step. Doug's reply at 15:28 to both
questions: "yes to both".

61. **A campaign's audience may be a static list or a dynamic list.** Both
    are supported. (10-20-26)
62. **A list is an ordered recipe of steps:** Add matching (widens), Keep
    only matching (narrows), Remove matching (excludes), records ticked in
    or out by hand, and a file import. Each step shows how many records it
    added or dropped. A **static** list runs the recipe once, is frozen,
    and is then edited by hand; a **dynamic** list runs the same recipe
    again before every send. One editor serves both, and the kind is one
    setting. Presented with it at 15:18 and not contested: membership of
    a list never overrides the checks made at send time — consent
    (rulings 9 and 19), a Do Not Contact or Disqualified exit, a dead
    address (ruling 15), one card per business (ruling 14) — and the
    sign-off count shows who was skipped and why. Still to be ruled: how
    hand edits survive a dynamic list's next run, which conditions a step
    may use, and whether a list belongs to one campaign or is reusable.
    (10-20-26)

### Doug's ruling (10-20-26, on which conditions a list step may use)

Put as a consequential decision: option A, a curated field list per record
type fixed in code; option B, any field through a general builder; option
C, a curated field list per type that administrators edit at `/setup`.
Doug's reply at 15:32: "c".

63. **A list step's fields come from a curated list per record type that
    administrators edit at `/setup`** (option C). Staff see only the
    reviewed fields, with plain labels and option values read live from
    the CRM; an administrator adds or removes a field without a deploy,
    validated against live CRM metadata and recorded in the settings
    history. Approved with it, as presented: a step may hold several
    conditions, all of which must match (either-or is two Add steps);
    operators follow the field's type (is one of / is not one of; contains
    / starts with; before / after / within the last N days; at least / at
    most; is empty / is not empty); the shipped default list is
    leads — status, source, industry, postal code; clients — engagement
    status, close date, industry; partners and funders — status, manager;
    contacts — type — with the full table brought to Doug in
    `build-plan.md` for approval; a field that leaves the CRM drops out
    of the list and is flagged on the recipe, never silently ignored.
    (10-20-26)

### Doug's ruling (10-20-26, on whether a list belongs to one campaign)

Put as a consequential decision: option A, a list lives inside its
campaign and is reused only by copying; option B, named lists on their own
screen that several campaigns use. Doug's reply at 15:47: "b".

64. **Lists are named records on their own *Lists* tab in Campaign
    Management, and a campaign picks the list it sends to** (option B). An
    edit to a list reaches every campaign using it at that campaign's next
    send. Approved with it, as presented: a change never reaches a send
    already under way (a static list stays as frozen; a dynamic list runs
    its recipe again only at the start of each send; ruling 13's typed
    piece count still guards a postcard); a list in use is retired, never
    deleted, and stays readable on the campaigns that used it; a recipe
    step may add or remove the members of another list, which is how a
    standing exclusion list works; each campaign records the list and
    version it sent to; the recipe, frozen membership and history live in
    the application database, like campaign links (ruling 31), and touches
    stay in the CRM — no CRM change; lists are edited by the Marketing
    Admin Team, the campaigns gate. (10-20-26)

### Doug's ruling (10-20-26, on hand edits to a dynamic list)

Put as a consequential decision: option A, hand edits become standing
"always include" / "always exclude" entries applied after the recipe on
every run; option B, a dynamic list takes no hand edits; option C, hand
edits last until the next run. Doug's reply at 15:49: "a".

65. **A hand edit on a dynamic list becomes a standing entry** (option A):
    "always include" or "always exclude", applied after the recipe on
    every run, shown in its own panel on the list with who made it and
    when, and removable. The send-time checks still apply to an "always
    include". Approved with it, as presented: on a static list a hand tick
    simply changes the frozen membership; a standing entry whose record no
    longer exists in the CRM is flagged, never silently dropped; each
    entry carries who, when and an optional note; a standing entry is not
    a Do Not Contact exit — a person no campaign may contact still takes
    the lead's Do Not Contact action. (10-20-26)

### Doug's ruling (10-20-26, on build plan § 9 question 17)

Put as a consequential decision: the lead record holds no industry, and the
Ohio filing carries none. Option A, add an industry field to the lead,
filled by imports, in the Review queue and in the lead's window; option B,
filter by the converted Company's industry only; option C, no industry on
leads. Doug's reply at 17:47: "a".

66. **A lead carries an industry** (option A). `CProspect.industry`,
    labelled *Industry*, a choice field whose options are kept identical
    to the Company's sector list (`Account.cIndustrySector`). Filled by an
    import whose file has an industry column, by the reviewer in the
    Review queue beside the Website and Email boxes, and in the lead's
    window. Optional, never a gate on Qualify. On conversion it carries to
    the Company by null-fill only. Its own CRM handoff and plan file;
    crm-test first, production at its slot, Boston with its release. It
    joins the lead's step fields (ruling 63). (10-20-26)

### Doug's ruling (10-20-26, on build plan § 9 question 18)

Put as a consequential decision: a funder record has no status, and on
crm-test only one of six funders carries a contribution or contact date.
Option A, filter on the date and amount fields that exist; option B, add a
funder status. Recommended: A. Doug's reply at 17:49: "b".

67. **A funder carries a status** (option B, against the recommendation).
    A choice field on `CSponsorProfile`, set by staff in Funder
    Management, and a step field for funders (ruling 63) in place of the
    inferred "lapsed by date". Decided with it, as follow-on detail: the
    options are drafted as Prospective · Active · Lapsed · Ended and
    confirmed in the CRM handoff; existing funders start empty — no
    status is guessed from dates — and a list treats empty as "not set";
    the field sits on the Details tab's Funding panel and as a Funder
    Management grid column; partners already carry `partnershipStatus`,
    so Partner and Funder Management stay alike with no partner change.
    Its own CRM handoff and plan file; crm-test first, production at its
    slot, Boston with its release. (10-20-26)

### Doug's ruling (10-20-26, on build plan § 9 question 19)

Put as a consequential decision: ruling 14 (one postcard per business,
ever) was written for cold prospects, and the postcard code checks every
card ever sent to a Company. Option A, ruling 14 applies to leads only;
option B, to every target. Doug's reply at 17:56: "a".

68. **"One postcard per business, ever" (ruling 14) applies to leads
    only** (option A). A card to a lead, or to the Company a lead converted
    to, follows ruling 14. A card reached through a client, partner or
    funder record is limited instead by "not already carded by this
    campaign". The sign-off screen names the skip reason either way.
    (10-20-26)

### Doug's ruling (10-20-26, on the campaign history notes)

Creating a campaign on crm-test logged "stream note … failed: HTTP 403 [No
create access.]" for every Campaign Management action. EspoCRM lets a user
post a note on a record only with stream access to that record
(`Classes/Acl/Note/AccessChecker.php`, read on crm-test), and the Marketing
Admin Role held stream *no* on both entities — so no non-admin's action left
a history note, against build plan § 1.2. Option A, grant stream *all*;
option B, leave it at no and rely on the action-history row. Doug's reply
at 23:00: "a".

69. **The Marketing Admin Role streams campaigns and leads** (option A).
    The role gains stream *all* on `COutreachCampaign` and `CProspect`, so
    every Campaign Management action posts its history note on the record.
    Applied through `scripts/migrate_outreach_roles.py` on crm-test first,
    then production at a Sunday slot and Boston with its release; the role
    standard is updated to match. `COutreachTouch` has no stream and needs
    nothing. (10-20-26)

### Doug's ruling (10-21-26, on the engagement's close date)

Found by the campaign lists L2 live pass: `CEngagement.closeDate` is
Read-only on crm-test and production, no formula sets it, and no engagement
on either CRM holds one (production has 7 Completed). A list step on Close
date never matches, and the email kind's ruling-25 rule falls back to the
date the engagement was created. Put as a consequential decision: option A,
clear Read-only and stamp the date automatically; option B, clear Read-only
only; option C, leave it and stop using Close date. Doug's reply at 22:44: "a".

70. **An engagement's close date is stamped when it closes** (option A).
    Read-only is cleared on `CEngagement.closeDate` (a plan file, every
    CRM). When an engagement moves into a closed status — Completed,
    Inactive or Abandoned — the application writes today's date into Close
    date if it is empty, from the Overview status picker, the Details tab
    and Client Administration; staff may correct it on the Details tab.
    Never overwrites a date. Until a date exists, ruling 25's rule keeps its
    created-date fallback. A backfill of the engagements already closed is a
    later question, once the CRM's history is checked for status changes.
    (10-21-26)

### Doug's ruling (10-22-26, on the lead identifier in every link)

Doug's requirement, 10-22-26 01:17: *"Every link we create, should contain
a cbm lead identifier. We will modify all of our forms to decide what should
be done with the information. For example if the form is a user registration
form, we could fill out all of the information so they could just confirm and
press a 'Register' button. So each form would decide what was appropriate,
but all of them could register the lead that initiated the form."* Verified
first: Constant Contact's standard editor merges a contact variable into a
link's address (`?p=[[custom.my_custom_field_name]]`), so no custom-code
email is needed; the merged link does not show in previews or test sends,
and the vendor's own click report tracks the base address only. Put as one
decision: option 1, the identifier belongs to the person (one code for
life); option 2, it belongs to the campaign (a fresh code per send). Doug's
reply at 01:22: "Option 1".

71. **Every link delivered to a known person carries that person's lead
    identifier**, after the campaign link: `/c/{link}/{code}`, the shape the
    postcard already uses. Postcard, email, text and call script carry it;
    a social media post reaches nobody in particular and carries the
    campaign link only. For email the mailing push writes the code into one
    vendor custom field, and the notice's links end in that field's merge
    tag. (10-22-26)

72. **The lead identifier belongs to the person, not to a campaign**
    (option 1). One unguessable code per lead, minted once and written to
    the vendor once; every later campaign reuses it, and the campaign link
    in front of it says which campaign was clicked. A leaked code stays
    valid until replaced, so the lead record gets a **New code** action,
    action-logged. Two campaigns in flight cannot overwrite each other's
    value. (10-22-26)

73. **Each form decides what to do with the lead it is opened for; every
    form attributes to it.** A form opened through a link resolves the
    code to the lead (and its contact and company, when promoted), chooses
    its own prefill — an event registration may fill everything and offer
    one Register button; another form may show less — and at delivery
    writes the lead onto whatever it creates, as the campaign id is written
    today (ruling 27). Ruling 16's echo rule now governs the postcard
    landing page only; a form's prefill is that form's decision. Standing
    cost, weighed by Doug: a forwarded email carries the code, so a form
    that prefills everything shows the original recipient's details to
    whoever holds the forward. (10-22-26)

### Doug's ruling (10-22-26, on build plan § 9 question 20)

Put as question 20: option A, the code lives in two CRM fields
(`CProspect.leadCode`, `Contact.cLeadCode`, copied at promotion); option B,
an application table the sandbox reset empties nightly. Doug's reply at
01:33: "a".

74. **The lead code lives in the CRM** (option A): `CProspect.leadCode` and
    `Contact.cLeadCode`, varchar 16, indexed, app-written and never
    Read-only (ruling 40's rule), one value copied from the lead to the
    contact at promotion and kept equal. The code survives the sandbox
    reset and is visible on the record; any role that reads the record can
    copy a link that opens as that person, which *New code* remedies.
    (10-22-26)

### Doug's ruling (10-22-26, on build plan § 7d.4's prefill table)

The seven-row table was put to Doug with the webinar sign-up row as his own
example and the other six as drafts. Doug's reply at 01:35: "confirm the
six as written".

75. **The per-form prefill table in build plan § 7d.4 is approved as
    written.** Event registration prefills everything the form asks and
    offers one Register button; information request prefills name, email,
    phone and company; request a mentor prefills name, email and phone plus
    company name, website and address; volunteer, partner and funder
    applications prefill name, email and phone, the two company forms also
    company name and website; the postcard landing page keeps ruling 16's
    business name and mailing address only. The server-side allowlist per
    form is the record of this table, and widening a row is a new ruling.
    (10-22-26)

### Doug's ruling (10-22-26, on who may change a campaign's owner)

A campaign's owner is the built-in Assigned User, set to the creator at
create (build plan § 2); Campaign Management showed it but offered no way
to change it. Doug chose to add an Owner picker to the campaign Overview,
then was asked who may use it: option A, any member of the Marketing Admin
Team; option B, the current owner only, plus administrators. Doug's reply
at 12:05: "a".

76. **Any member of the Marketing Admin Team may change a campaign's
    owner** (option A). The Overview carries an Owner picker listing the
    team's active members; the save writes the campaign's Assigned User and
    is action-logged. Standing cost, weighed by Doug: anyone on the team
    can take a campaign over without asking; the action log is the record,
    nothing prevents it. (10-22-26)

### Doug's ruling (10-22-26, on the lead code's field rules)

The CRM handoff's dry run (`lead-code-crm-handoff.md` § 2) found that the
Marketing Admin Role cannot edit a Contact on crm-test, so its rule on
`Contact.cLeadCode` blocks nothing today, while five staff roles (Client
Assignment, Mentor Administration, Partner Manager, Sponsor Manager,
Mentor) can edit a Contact. Put as: option A, keep the two rules on the
Marketing Admin Role and keep the field off every layout; option B, add
the rule to all five roles. Doug's reply at 12:40: "a".

77. **The lead code's field rules stay on the Marketing Admin Role
    only** (option A): `CProspect.leadCode` and `Contact.cLeadCode`, read
    yes, edit no. The two code fields are kept off every layout, which is
    what keeps the other staff roles off them. Standing cost, weighed by
    Doug: adding either field to a layout exposes it to hand editing by
    any role that edits the record; a hand edit breaks that person's
    links until *New code*. (10-22-26)

### Doug's ruling (10-22-26, on the owner handoff refused by the CRM)

The live check of ruling 76 on crm-test, as Mark Marketing: making himself
the owner saved; handing the campaign to Sharon Rose was refused by the CRM
(*read access to the User record this COutreachCampaign links to*). The
Marketing Admin Role held no User grant beyond the default, so it could
assign a campaign to itself alone. Put as: option A, grant the role User
read; option B, write the owner under the org-wide API key. Doug's reply at
12:44: "a".

78. **The Marketing Admin Role reads every User** (option A): `User` read
    all, edit own — the shape the Client Assignment Role was given on
    09-07-26 — applied by `scripts/migrate_outreach_roles.py` on every CRM.
    The owner save keeps running as the signed-in user, so the CRM's own
    check stands and its history names the person. Standing cost, weighed by
    Doug: marketing staff can read every user record, names and email
    addresses included. (10-22-26)

### Doug's rulings (10-22-26, on the import tool)

Doug opened the Marketing Management redesign at 22:13 by asking why the
Leads tab carries an Import button beside a separate Imports tab (both open
the same dialog; no ruling chose two). He then described the import he
wants: templates for the monthly spreadsheets that arrive from the same
source in the same shape, recognition of the matching template, a mapping
screen when none matches, a preview that walks through the rows, and a
rehearsal with a summary before confirmation. Each point below was put one
question at a time, with a recommendation, between 22:29 and 22:46;
Doug's answer is quoted. Recorded at his instruction ("Record those").

79. **Import templates are shared by the Marketing Admin Team.** Anyone
    on the team uses, edits or deletes any template. A template holds the
    column mapping, the fixes (ruling 82), the Lead Source, the list source
    and *Qualified by*. Decided by Claude and announced; Doug did not push
    back. (10-22-26)
80. **The import reads Excel as well as CSV.** For a workbook with several
    sheets, the user picks the sheet. Decided by Claude and announced; Doug
    did not push back. (10-22-26)
81. **Recognition suggests the closest template and shows every
    difference** — new columns, missing columns, likely renames. The user
    resolves each and may save the result as an update to the template. A
    required column with no match (business name, or any part of the
    mailing address) stops the import until it is mapped. Doug: "closest
    match with differences shown". Standing cost: the system will sometimes
    suggest the wrong template, so the differences must be shown plainly
    enough to be noticed. (10-22-26)
82. **With no matching template, the user maps the columns, with four
    fixes saved in the template**: split a full name into first and last;
    join two columns into one; set a fixed value for a field the file
    lacks; ignore a column. Each fix is picked from a list beside the
    column, never written as a formula. Phone and ZIP normalisation stay
    automatic. Doug: "mapping plus fixes". Standing cost: a more complex
    mapping screen, and a split name is sometimes wrong — the preview's
    walk-through is where that is caught. (10-22-26)
83. **The preview processes every row and is also the rehearsal.** It shows
    the outcome counts (new lead, fills an existing lead, duplicate of a
    company, invalid), each a filter on a row-by-row walk-through that sets
    the spreadsheet values beside the lead fields they become, with each
    problem row's reason and a way to exclude the row. Nothing is written
    until the user confirms the summary; confirming writes exactly what the
    preview showed. The flow is: choose or confirm the template, preview,
    confirm, write. Doug: "yes, rehearsal", "walkthrough plus prob list",
    "merge them". Standing cost: the preview opens only after every row has
    been checked against the CRM — a few minutes for a large file.
    (10-22-26)
84. **A row matching a lead an earlier import created fills that lead's
    empty fields and never overwrites.** Today such a row (same Lead Source,
    same external reference, else same business name and ZIP) is skipped
    outright. The template should name the source's reference column, the
    reliable month-to-month key. Doug: "fill only empty fields". (10-22-26)
85. **A row matching an existing Company or Contact leaves that record
    alone** — today's behaviour stands: the import creates a lead, closes it
    at once as a Duplicate and links it to the matched company. Doug: "leave
    record alone". Standing cost: a gap on a client's record that the list
    could have filled stays empty. (10-22-26)
86. **The summary after writing offers *Show these leads*** — the Leads
    tab filtered to this batch. No *Add to a campaign list* there: campaign
    lists already select by batch. Decided by Claude and announced; Doug did
    not push back. (10-22-26)
87. **An import can be undone for its new leads only.** *Undo this import*
    on the import history deletes every lead the batch created that nobody
    has touched since (no status change, no campaign membership, no call or
    note); touched leads are listed and left for a person to decide. Fields
    the batch filled on existing leads stay filled. Doug: "new leads only".
    Standing cost: a wrong fill cannot be reversed — though a fill only ever
    wrote into an empty field. (10-22-26)
88. **Import lives only on the Imports tab; the Leads tab loses its Import
    button.** The Imports tab holds the templates, the history, the undo and
    the import itself. Doug: "remove it". (10-22-26)

### Doug's rulings (10-22-26 and 10-23-26, on lists, Constant Contact and event promotion)

The same redesign session moved to the Lists tab at 22:53. Each point was
put one question at a time, with a recommendation; Doug's answer is quoted.
Along the way Doug corrected his own use of "lead" ("My mistake, I used the
term lead too broadly"): an event registrant is a Contact typed Prospect
with the marketing opt-in, never a lead, so rulings 19 and 41–43 stand and
registrants are emailable. Recorded at his earlier instruction to record
each tab's answers when the tab is done.

89. **Marketing Management is one page with six tabs.** Lists and Calls
    become tabs on the main page beside Leads, Campaigns, Review and
    Imports; no tab opens a browser tab. Their code may stay in separate
    files the page loads. Build plan § 7c.6 had asked for a Lists tab; the
    v0.270.0 build made a separate page with no recorded reason. Doug:
    "both, one page six tabs". Standing cost: the rehousing work, and an
    unsaved list must warn before a tab switch. (10-22-26)
90. **A list's members are described by Include and Leave out, not by
    steps.** *Include* holds one or more groups — a record type with
    conditions, everyone on another list, or the records a file names — and
    a record in any group is on the list. *Leave out* holds the same kinds
    of group, and Leave out always wins. Step order, and Add / Keep only /
    Remove, are gone. Staff building lists are "several staff who are not
    technical, and will use the same lists repeatedly and only make changes
    when necessary". Doug: "replace the steps". Changes ruling 62. Standing
    cost: a list relying on step order is rebuilt by hand (only crm-test
    test lists exist). (10-22-26)
91. **Static and dynamic mean what the words say.** Doug, word for word:
    "The static list should be a list where the user performs searches of
    any contact, and clicks on the contacts to add to the list. It is truly
    static, and manually created. They could do a search, select all and
    add to list if they wanted, but there is never a search or query
    associated with the list. The dynamic has a search or query that is
    associated with the list. Whenever the list is used, it executes the
    search and uses those contacts." Ruling 90's Include / Leave out is the
    dynamic list's search. (10-22-26)
92. **A dynamic list stays a pure search; exceptions live in static
    lists** (option 2). A person kept off a dynamic list is added to a
    static exclusion list (for example *Do not invite*) that the dynamic
    list leaves out. The dynamic list's member grid carries an **Exclude**
    button that asks which exclusion list and adds the person to it; a new
    dynamic list offers to leave out an exclusion list when it is created.
    Doug: "2". Replaces ruling 65's standing entries. Standing cost: a new
    dynamic list has no exclusions until one is added. (10-22-26)
93. **A list's kind is fixed when it is created.** A dynamic list offers
    *Copy current members to a new static list* for a frozen snapshot; the
    Static / Dynamic switch goes. Decided by Claude and announced; Doug did
    not push back. (10-23-26)
94. **A static list is filled inside the list.** *Add people* opens the
    same search panel the dynamic builder uses, plus a name or email box;
    staff tick people or select all and add them, copied once, no search
    saved. No *Add to list* on the other grids for now. Doug: "inside the
    list". (10-22-26)
95. **A list can keep a copy in Constant Contact, one Constant Contact list
    per list, kept current** (option A). A tick on the list; the worker
    keeps the copy in step every night, and *Sync now* runs it on demand,
    by the standing mailing list's rules: the email consent filter, add the
    difference, remove the difference (never deleted from the account),
    never re-add an unsubscribe, unsubscribes written back to the CRM.
    Renaming the list renames the copy; retiring it stops the sync and
    never deletes the copy. Replaces the campaign push's one new
    Constant Contact list per campaign. Doug: "yes, both". Standing cost: a
    scheduled email's recipients still change with the nightly sync until
    it is sent. (10-23-26)
96. **The Constant Contact send report is part of this redesign.** Each
    night the app reads what Constant Contact sent and records one entry
    per recipient on the campaign — delivered, bounced, opened, clicked —
    so "who was emailed" is exact. Staff tell the app which Constant
    Contact email belongs to the campaign by picking it from recent sends;
    *Mark as sent* becomes a confirmation, not the record. The campaign
    gains a **Recipients** view with search and export. Doug: "yes, both".
    (10-23-26)
97. **An event is promoted by one campaign per channel, grouped under the
    event** (option B). A **Promote this event** button on the event
    creates the email, text and postcard campaigns together, each
    pre-filled with the event, its links and the chosen list. The event
    shows a roll-up per campaign — reached, registered, attended — plus a
    *No campaign* line. One registration is credited to one campaign, the
    first that brought it. Doug: "yes". Standing cost: staff see several
    campaigns, and a promotion not tied to an event has no grouping.
    (10-23-26)
98. **The list page layout is approved as drafted.** Top line: name, kind,
    member count broken down by channel ("Email 1,190 · Text 310 ·
    Postcard 12"), and the Constant Contact copy's status with *Sync now*.
    A dynamic list states who is on it in plain sentences, with *Edit*
    opening the builder; a static list shows *Add people* and *Remove*. The
    member grid has search, sort and export, and on a dynamic list says
    which Include group brought each person in. *Used by* lists each
    campaign with its date and reach. The Lists index shows name, kind,
    members, the Constant Contact tick and when last used. Doug: "looks
    good". (10-23-26)

### Doug's rulings (10-23-26, on the Campaigns tab)

The same session, after the Lists tab. Each point was put with a
recommendation; Doug's answer is quoted. Recorded at his instruction
("record them and move to leads and review").

99. **A campaign always sends to a list.** Each channel's built-in rule
    (the postcard, email, text and call rule tick boxes) becomes a
    ready-made dynamic list supplied with the system, picked like any other
    list. Each channel's consent and legal rules still apply on top
    automatically — no email without the marketing opt-in, no text without
    the SMS consent, one postcard per business (ruling 14), exits and dead
    addresses — so a list can never cause an unlawful send. Doug: "lists
    only". Standing cost: a one-off campaign needs a list picked or made
    first. (10-23-26)
100. **The campaign page has a progress strip and six single-purpose
     tabs.** The strip shows Draft, Ready, Signed off, Sent and Results,
     highlights the current stage and names the one next action. *Sent*
     means, per channel: postcard handed to the mail vendor at sign-off;
     text sent through the texting service at sign-off; call list opened to
     callers at sign-off; email sent by staff in Constant Contact and that
     email picked in the app (ruling 96). The tabs: Overview (facts,
     partners, funders, event, notes); Audience and content (the list and
     its reach, the channel's content); Links (the personal link form made
     the obvious one to copy); Recipients (ruling 96, replacing the Touches
     table); Responses; Results (today's Analytics). Doug: "looks good".
     (10-23-26)
101. **The Campaigns grid is flat, with Event, Partners and Funders
     columns.** Columns: Campaign, Channel, Stage, Event, Partners,
     Funders, Owner, Dates, Reached, Responses; Event, Partner, Funder,
     Channel and Stage are also filters, and the Event cell links to the
     event's roll-up (ruling 97). Doug: "flat with an event column and with
     partner, funder columns". (10-23-26)
102. **+ New campaign asks only for the essentials** — channel, name,
     owner (the creator by default), and optionally event, partners and
     funders — and opens the campaign in Draft. *Promote this event* fills
     the same fields from the event for each channel. Content, list and
     dates are set on the campaign's page. Decided by Claude and announced;
     Doug did not push back. (10-23-26)

### Doug's rulings (10-23-26, on Leads and Review)

The same session moved to Leads and Review at 00:20. Midway Doug rejected
Claude's account of how a Qualified lead holding only a website and an
address is reached ("That is not an acceptable explanation"), and stated
the goal of lead management, word for word: "the goal of lead management is
to progress companies from knowing very little, to having a great deal of
information that identifies them as a likely candidate for mentoring. The
lead UI is designed to provide information about all leads in a way that
allows users to understand and further qualify and find ways to contact."
The rulings below follow from that goal. Each was put with a
recommendation; Doug's answer is quoted.

103. **Review stays a tab of its own.** Its search, filters and bulk
     actions are the Leads tab's, built once and shared. Doug: "keep review
     as its own tab". (10-23-26)
104. **A lead stays a lead, however much is known, until the owner
     responds.** The Leads tab is the home of everything not yet contacted,
     and the ladder (ruling 105) shows how far along each lead is; no
     separate Pipeline view. Settled by Doug's model of lead management;
     announced, not contested. (10-23-26)
105. **Qualification is one ladder of five levels:** Unqualified;
     Qualified – Identified (real and a possible candidate, no named person
     or direct line — typically a postcard); Qualified – Contactable (a
     named person and a phone or an email — a call or a personal email);
     Qualified – Referred (introduced by a partner or someone trusted, with
     a phone or an email — personal outreach naming the referrer);
     Disqualified. A referred lead with no phone or email is Identified,
     its referrer shown in its details. Doug: "The terms unqualified, and
     disqualified still hold. But then we need different levels of
     qualification", then "one ladder". Refines ruling 42. (10-23-26)
106. **The system places the level, staff may set it, and it only moves
     forward.** Doug, word for word: "The system will place the level
     whenever something changes on a record. But a User can set it manually
     at any time, and the system will not move it backwards." Unqualified,
     Qualified and Disqualified remain staff judgements (except ruling
     111). After a manual setting, the system moves a lead forward only
     when the change itself adds what the higher level needs — a new phone,
     email, contact name or referrer; an unrelated edit leaves the level
     alone. Doug: "only new facts move it forward". (10-23-26)
107. **A Contactable or Referred lead may be emailed personally.** One
     email to one person, written and sent by a named person from their own
     CBM mailbox through the application's compose; never in bulk, never
     through Constant Contact; a one-line way to say no in every message, a
     "no" marking the lead Do Not Contact; every message logged on the
     lead. Doug: "Allow personal email." Amends ruling 19, whose "no cold
     email" now means no bulk email without consent. Standing cost: CBM
     writes individually to people who never opted in; Claude's
     understanding, not legal advice, is that United States law permits it
     with an opt-out and the postal address. (10-23-26)
108. **Personal outreach stays in Marketing Management, by a Marketing
     Admin Team member assigned to the lead.** Doug, word for word: "leave
     it in the marketing admin, and we assign a marketing team member to
     make contact personally." Mentors are not involved before the owner
     responds. The lead gains *Assigned to* (team members only); the Leads
     grid an Assigned to column and a *Mine* filter; the lead *Email* (ruling
     107) and *Log a call*; outcomes *Interested* (converts, as ruling 47),
     *Not interested* (ends outreach with a reason) and *No reply yet*.
     The routine parts decided by Claude and announced. (10-23-26)
109. **The email sync recognises leads' email addresses.** A reply is
     attached to the lead as a conversation, the lead is flagged
     *Replied* with a prompt to convert, and the Leads grid gains a
     *Replied, not yet converted* filter. Doug: "sync". Standing cost:
     every mailbox is matched against thousands of lead addresses, and the
     matching must stay exact. (10-23-26)
110. **Review is the research queue, in two modes:** *Judge Unqualified
     leads* (website and email inline, qualify or disqualify) and *Find
     contacts for Identified leads* (contact name, phone and email inline).
     Both keep the type-and-Enter flow; AI research is a button that fills
     suggestions for the reviewer to accept. Doug: "research queue with two
     modes". (10-23-26)
111. **An import template carries the qualifying judgement.** The template
     names the level its rows enter at (for example a chamber's member
     list enters Qualified); the system then places each row — Referred
     with a phone or email and the partner as referrer, else Identified.
     The preview (ruling 83) shows every row's level before anything is
     written. Doug: "your recommendation". Replaces ruling 18's
     every-list-row-enters-Unqualified and generalises ruling 53. Standing
     cost: one template setting qualifies every future row from that source
     unseen but for the preview. (10-23-26)
112. **No screen cites a ruling number;** every hint is plain words. The
     rulings stay in the documents. Decided by Claude and announced; Doug
     did not push back. (10-23-26)
113. **The Leads tab and the lead's details are approved as drafted.** The
     tab: counts per level (and *Replied, not yet converted*) across the
     top, each a filter; a short filter row (search, Assigned to with
     *Mine*, Lead Source and batch, place, *More filters*); columns
     Business, Level, Contact person, Reach (postcard, phone, email lit or
     dim), Fit, Assigned to, Lead Source, Last activity; bulk Assign to,
     Disqualify, Do Not Contact, AI research. The details: a header with
     level, assignee, *How we can reach them* and the actions (Email, Log a
     call, Set level, Assign, Convert); *What we know* grouped Business,
     Person, Fit with empty fields shown as gaps; *Where it came from*; one
     Activity timeline. Doug: "looks like a big improvement". (10-23-26)

### Doug's rulings (10-23-26, on Calls)

The last tab of the session, from 01:15. Recorded at Doug's instruction
("record them and draft the build plan").

114. **Callers from other teams open Marketing Management and see only the
     Calls tab,** listing only the calls they make. Ruling 36 stands: a
     call campaign names its calling teams, and the server checks each
     campaign's callers, so the protection never rests on hidden tabs. For a
     caller outside the Marketing Admin Team the portal tile reads
     *Campaign calls*. Keeps ruling 89's one page. Doug: "approved".
     (10-23-26)
115. **Calls holds campaign call lists only.** Personal outreach to a lead
     assigned to you (ruling 108) is worked from the Leads tab's *Mine*
     filter. Both record the same kind of call with the same outcomes, and
     both appear on the lead's Activity timeline. Decided by Claude and
     announced; Doug did not push back. (10-23-26)
116. **The Calls tab layout as drafted.** Top: campaign picker, a count
     ("38 left to call · 12 called today") and the campaign's brief,
     collapsible. The call list: Business, Person, Number (click to dial),
     Level, Last attempt, Attempts; call-again rows sink with their time. A
     row opens a side panel without leaving the list: *What we know*, the
     personal link with Copy, and the outcomes No answer, Call again (with a
     time), Interested (asks for an email or website, then converts), Not
     interested; recording one moves to the next row. Finished calls
     collapse into *Done today*. Doug moved straight to recording without
     changes; Claude records the draft as accepted, open to his correction
     at the build plan's review. (10-23-26)

### Doug's rulings (10-23-26, on build plan § 7e.12's nine Drafts)

Claude reviewed the nine Drafts against the code after building step M1
(v0.279.0) and put each with a recommendation, on a runbook page and in
full in chat, at 03:42. Doug at 03:53: "approve as recommended". Six Drafts
stand as written; Drafts 4, 6 and 7 stand as Claude's recommended change,
not as the plan drafted them.

117. **Placement runs inline and in a 15-minute sweep, with the "set by
     hand" snapshot in the application database** (Draft 1 as written),
     plus one rule: a manual level with no snapshot — the sandbox empties
     that table nightly — is never moved by the sweep. Standing cost: a
     lead edited in the CRM's own screens can take up to 15 minutes to
     change level, and the by-hand history is split between the CRM (who,
     when) and the application (the facts). (10-23-26)
118. **Only assigned leads are matched by the email sync** (Draft 2 as
     written). A reply to personal outreach always comes from an assigned
     lead (ruling 108). Narrows ruling 109's wording. Standing cost: a
     lead who writes in unprompted, with no assignee, reaches info@ as
     today and is not captured on the lead. (10-23-26)
119. **A touch without a campaign carries personal calls and emails**
     (Draft 3 as written): the touch's campaign link becomes optional and
     its channel gains *Personal call* and *Personal email*. Standing cost:
     the CRM handoff clears a required flag on a live entity; every
     per-campaign count must ignore campaign-less touches (the reporting
     code already does). (10-23-26)
120. **A sender's mailbox is their mentor profile's chapter address, else
     their own user address when it is on the chapter's mail domain**
     (Draft 4 as recommended, NOT as drafted). The compose read only the
     linked mentor profile, and a Marketing Admin Team member usually has
     none, so the draft would have refused ruling 108's ordinary case. The
     same resolution feeds the sync scopes of ruling 118. Standing cost: a
     second lookup in the comms resolver; the address must still be a real
     licensed mailbox for the Gmail delegation. (10-23-26)
121. **A Person found by research fills the lead's own person fields**
     (Draft 5 as written) where they are empty, and creates no Contact.
     Ruling 43 stands: a Contact is made only at first contact. (10-23-26)
122. **Every personal email ends with the opt-out sentence AND the
     chapter's postal address** (Draft 6 as recommended, NOT as drafted).
     The sentence: "If you'd rather not hear from us, reply and say so and
     we won't write again." The address comes from a new setting, filled
     in at /setup on each deployment; the server appends both when the
     message lacks them. Ruling 107's own cost line names the postal
     address as part of what makes the email lawful. Standing cost: one
     new setting. (10-23-26)
123. **The import's preview runs in the delivery worker, with the import
     batch row carrying its status and the page polling that row** (Draft
     7 as recommended, NOT as drafted). The web process's requests are cut
     off after about a minute (campaigns/CLAUDE.md, 10-20-26), and the
     enrichment run table was built for research runs. Standing cost: one
     worker loop and two columns on `import_batch`. (10-23-26)
124. **The send report's vendor endpoints are built from the published
     reference and checked by the first live run** (Draft 8 as written),
     on crm-test's own Constant Contact account. Standing cost: that run
     may reshape build plan § 7e.9's report step. (10-23-26)
125. **The ready-made lists are system lists** (Draft 9 as written):
     undeletable, copyable, named *All leads for postcards*, *Opted-in
     prospects (Engaged and later)*, *Prospects with text consent*, *Leads
     and prospects with a phone* and *Dormant clients (a year)*; the
     sandbox seeders recreate them after each reset. (10-23-26)

### Doug's ruling (10-25-26, on where the lead code's D2 and D3 go)

After D1's live pass, put as one decision: option A, D2 next and D3's
pieces built inside the redesign steps that rewrite that code anyway;
option B, D2 and D3 now, pausing the redesign about four days; option C,
both after the redesign. Doug's reply at 11:13: "a".

126. **The lead code's D2 comes next, and D3 rides the redesign**
     (option A). D2 — each form's prefill, the *Not you?* line, the
     registration's one press — waits only for the session building M2
     to finish. D3's pieces are built inside the § 7e steps that rewrite
     the same code, never twice: *New code* with M2, the vendor field and
     the paste-into-a-notice address with M7, the caller's link with M10.
     Standing cost, weighed by Doug: an email carries no code until M7.
     (10-25-26)
127. **An undone import's leads are deleted under the org-wide key, and
     the application's API role gains delete on the lead record** (option
     1 of three). Put as a consequential decision for M4 (build plan
     § 7e.7, ruling 87): no role could delete a lead; option 1 keeps
     deletion a machine write, action-logged with the person who pressed
     Undo, like placement, codes and conversion; option 2 gave the
     Marketing Admin Team a hand delete right on every lead; option 3 left
     the leads Disqualified. Doug: "1". Standing cost: one more role cell
     in `marketing-redesign-crm-handoff.md` § 4 on every CRM (crm-test by
     script before M4's live pass, production at the arc's slot, Boston
     with its release); the CRM's own history shows the deletion as the
     application. (10-25-26)
128. **The lead's page gets the full email composer, shared with the
     session tools** (option 2 of two). Put as a consequential decision
     for M5 (build plan § 7e.5, ruling 107): option 1, a small compose on
     the lead's page (To fixed, Subject, a rich-text body, the signature);
     option 2, the session tools' full composer — templates, attachments,
     drafts — lifted from `sessions/frontend/app.js` into
     `frontend/shared/` so both pages serve one component, with Cc/Bcc,
     the record's Documents and reply off for a lead (one person to one
     person; a lead has no Drive folder). Doug: "Full email composer".
     Standing cost: about two days to lift the component before the
     outreach work, and the session tools re-tested on the shared one.
     (10-25-26)

### Doug's rulings (10-27-26, on the Lists tab, redesigned)

Doug called the built Lists tab (v0.289.0–v0.291.1) "terrible". A first
redesign that kept one combined list page was rejected. Doug then set out
what was wrong; his message is quoted word for word in ruling 129. Claude
read it back as seven points, and Doug answered the two decisions that
followed one at a time. The four screens were drawn as a design canvas,
https://claude.ai/artifact/H8TMg1nrFDbusQikSeYQSH, and approved at 19:10.
These rulings replace ruling 98's layout. Rulings 90–95 still govern what
a list is and how it behaves.

129. **The Lists tab opens on a list view built for finding a list, and
     Edit and View are separate screens.** Doug, word for word: "The
     primary UI of the lists tab should be a list view that allows users
     to review a large number of lists, and quickly locate the one that
     they are looking to use. They would like to enter text into a search
     to narrow the list. Then they need to see the full name (which will
     be long to make it easy to understand the list), they type, # of
     members, last used/updated, if it is linked to constant contact, and
     notes. The UI should support turning on a preview mode, so that as
     they click on a row, or press the arrow key to select a new row the
     preview will show more details in a panel on the right side of the
     screen. Then the user can edit a list, and that is where your nice
     looking list UI can display the settings and make changes, or they
     can View the list and see a new windows that shows a grid of the
     members of the list. It does not make sense to combine these screens
     into something that is not optimal for anything, instead make each
     screen optimized for the task being performed by the user." Replaces
     ruling 98. (10-27-26)
130. **View opens the members grid in its own browser tab, reused for
     each list** (option A of two). Option B kept View on the Marketing
     Management page with a *Back to lists* link. Doug: "a". This amends
     ruling 89 for this one screen; every other tab still stays on the
     page. Standing cost: one screen breaks the one-page rule. (10-27-26)
131. **Every dynamic list's member count is kept current: counted every
     night, and again whenever someone asks** (option A of two). Option B
     counted a list only when someone ran it, as built. Doug: "a".
     Standing cost: a nightly job that makes more calls to the CRM, and
     the first count of a large list takes a few seconds. (10-27-26)
132. **The four screens are approved as drawn** on the canvas named above.
     The screens are the list view with preview, the View tab, Edit for a
     dynamic list and Edit for a static list. Doug: "approved". The build
     is planned in `build-plan.md` and approved before any code changes.
     (10-27-26)
133. **Personal outreach is for staff with a real chapter mailbox; the
     switch goes on without the ruling-120 fallback tested** (Doug's "1",
     11-04-26, after the M5 live pass). The pass ran as a user with a
     mentor profile; Mark Marketing, the sandbox marketer, has no real
     mailbox, so the fallback to a user's own address could not be tried.
     Read from the code, not run: such a user's composer opens, Send is
     refused in words ("Couldn't send the message from … — the mailbox
     refused"), nothing leaves, and the mail sync writes one worker-log
     warning per pass for that mailbox while a lead is assigned to them; no
     alert email. Amends ruling 120 by adding the rule; does not change its
     resolution. Standing cost: the refusal comes at Send rather than
     before the composer opens, and the log noise; refusing up front is a
     later build if anyone meets it. (11-04-26)
134. **New code moves into an Other actions menu on the contact's record
     page** (Doug's "a", 12-04-26, raised from User Administration, which
     links a user's Contact to that page). Doug: "Shouldn't it be on the
     right side of the screen along with any other appropriate actions."
     The button leaves the top of the Overview; an *Other actions ▾* menu
     at the right of the page's tab row holds it, and choosing it opens a
     pop-up that says what the code is, when to replace it and what an old
     link does afterwards, with *Make a new code* or *Cancel*. The press-
     twice confirmation is replaced by the pop-up. Who may use it, the
     endpoint and the action log are unchanged (build plan § 7d.1). Built
     by a session outside this arc, with Doug's approval. Standing cost: a
     marketer looks for it in a menu rather than on the Overview; the lead's
     record in Marketing Management keeps its own button as it is.

135. **The retired lead-model words are removed from each CRM** (Doug's
     "a", 12-04-26, on `coutreach-lead-model-crm-handoff.md` § 6). Removed:
     the options *Unverified*, *Qualified*, *Lead* and *Warm Lead* of
     `cFunnelStage` and `cEntryStage` on Contact and Account, and *Already
     known* and *Unqualified* of `CProspect.sideExit`; the fields
     `funnelStage`, `entryStage` and `entryDoor` on `CProspect`. One CRM at
     a time, crm-test first, then production at a Sunday slot; each only
     after `scripts/migrate_lead_model_values.py`'s dry run on that CRM
     reads zero records on an old value. Boston takes the arc's CRM changes
     with them already removed. Verified before the question: no
     application code reads or writes any of them. Standing cost: one CRM
     change and one container dry run per CRM; a removed option strands any
     record still holding it, hence the zero count first. (12-04-26)

136. **The engagements closed before the stamp get their close date from
     the CRM's history** (Doug's "a", 12-04-26; the later question left
     open by ruling 70). A script finds each engagement in Completed,
     Inactive or Abandoned with no Close date and writes the date of the
     status-change note that moved it into its closed status. It never
     overwrites a date, leaves the field empty where no such note exists,
     and is a dry run by default. crm-test first, then production; Boston
     with its release. Where no note exists, ruling 25's created-date
     fallback stays. Read from `prds/action-history-plan.md`, not checked
     live: the engagement's status is audited, so the notes exist; how far
     back they go is read by the dry run. Standing cost: one script and a
     container run per CRM; engagements closed before auditing began keep
     the fallback. (12-04-26)
     (12-04-26)

137. **Member counts like Mentor in rulings 21 and 37** (Doug's "a",
     12-09-26; `OPEN-ITEMS.md` #102, `prds/member-onboarding-plan.md`
     Phase 2). A Contact typed Member is one of the chapter's own people
     (#102 ruling B, 12-09-26), so Member joins the relationship types of
     both rules: appending Member removes Prospect (the relabel of ruling
     21), and the information request and registration doors leave
     `cFunnelStage` untouched on a matched Contact whose `cContactType`
     holds Member (ruling 37). Administrator stays outside both rules:
     staff are not a marketing relationship. A Contact typed Member that
     already holds a stage keeps it; nothing is rewritten. Standing cost:
     a Member who is also still being marketed to no longer advances on the
     ladder from those doors. (12-09-26)

### Doug's ruling (12-14-26, on the grid standard and the Leads tab)

138. **The grid standard replaces two parts of ruling 113 on the Leads
     tab.** Doug's grid standard (rulings GS1 to GS11 in
     `prds/grid-standard-plan.md`, made after a review of every grid in
     the product) replaces the counts per level across the top that each
     filtered, and the short filter row with *More filters*. In their
     place the Leads tab has the one **Filter** panel, the **Clear**
     button and the "Filtered by" label of every grid. Level and
     *Replied, not yet converted* are filters in the panel. The pager is
     replaced by loading further leads as the member scrolls. Nothing
     else in ruling 113 changes: the columns, the bulk actions and the
     lead's details stand as approved. Doug, on the counts: "Counts do
     not matter for this operation." Standing cost: the number of leads
     at each level is no longer on the page at a glance; it is read by
     choosing that level in the panel. (12-14-26)

139. **The grid standard replaces parts of rulings 116 and 132 across
     the rest of Marketing Management.** It follows from Doug's grid
     standard (rulings GS1 to GS11, `prds/grid-standard-plan.md`), as
     ruling 138 did for the Leads tab. Ruling 116, the Calls tab: the
     campaign picker at the top is the Campaign filter in the **Filter**
     panel, and the count line is the toolbar's count, without "called
     today"; that number is in the heading of *Done today*. Ruling 132,
     with 129 and 98, the Lists screens: on the list view the search with
     its count, the Type and other chips and the Preview switch are
     replaced by the toolbar, the panel and a *Show preview* button; on
     View, the Reachable by chips, Columns, rows per page and the pager
     are replaced by the panel and by loading further members as the
     member scrolls, and every column is always shown; on Edit for a
     static list, its search and pager likewise. Rulings 96, 101 and 110
     stand unchanged. The three older Lists screens, shown only where
     the newer list screens are switched off, are left as they were.
     (12-14-26)

### Doug's ruling (12-22-26, on entering a lead by hand)

Put as `prds/155-new-lead-by-hand-plan.md`, which Doug approved on 12-29-26 with its text for this ruling.

140. **A marketer may enter one lead by hand.** Doug: "there is no way to add one business someone mentions in conversation." The **+ New lead** button on the Leads tab makes one lead, written as the signed-in person, with the Lead Source **Entered by hand** unless another is chosen. A business mentioned in conversation is an outside source, so ruling 41 holds. The lead follows the import's rules through the import's own code: a match with a known company or contact is saved as a Duplicate, never refused (rulings 12, 50, 85); no Company or Contact is made (ruling 43); with a website or an email it enters Qualified, on the judgement of the person who entered it, who is recorded as *Qualified by*; with neither it enters Unqualified (ruling 42). Only the business name is required. A business name the chapter already holds as a lead asks before a second is made. This settles the drafted last sentence of ruling 48: the other staff screens that create records still create no lead. It changes ruling 24: a person who wants help still comes through the website forms, but a business that is only mentioned may be entered by hand. It changes ruling 23 in the same way for one business a partner mentions; a partner's list is still a file. Standing cost: a lead entered with a website or an email counts as Qualified with no second person's review. (12-22-26)

### Doug's rulings (12-16-26, on marketing lists by any field)

Made in the design session of open item 141, one question at a time. The
questions, the options refused and the costs stated are in
`prds/141-list-contact-fields-plan.md`, where these are LF1 to LF11. They
hold where the setting *Campaign list query* is on; where it is off, the
earlier rulings stand unchanged. Number 140 is kept for the ruling on
entering a lead by hand (open item 155).

141. **Fields are added per list,** by the person who builds or edits the
     list (LF1). Doug: "a". (12-16-26)

142. **The picker offers every field the signed-in user may read** (LF2),
     chosen against the recommendation of a curated list. Doug: "c". Ruling
     147 settles what "may read" means. **This replaces ruling 63** where
     *Campaign list query* is on: no curated list limits a list's fields.
     (12-16-26)

143. **Fields can be added for a lead and a Contact** (LF3). Doug: "b".
     Replaced the same day by ruling 148. (12-16-26)

144. **Lists read the CRM's database directly, read-only** (LF4). Doug: "Go
     directly to the database. We control it, and it is read only. Why are
     we being limited by a shitty crm api?" (12-16-26)

145. **The application connects to the CRM's database directly** (LF5), over
     an encrypted connection, as a database user that can only read, the
     server's firewall admitting the application alone. Doug: "A".
     Standing cost: heavy queries share the CRM's machine, so every query
     carries a time limit. (12-16-26)

146. **The connection runs over DigitalOcean's private network** (LF6), so
     the database's port is never open on the public internet and there is
     no monthly charge. Doug: "a". Standing cost: Lakeside keeps today's
     lists, because its CRM server is in another account. (12-16-26)

147. **Every field is offered to everyone who may open Marketing Management,
     less those a CRM administrator names** at System Settings, *Campaign
     list withheld fields* (LF7). The CRM's own field rules play no part.
     Doug: "b". Standing cost: a private field may be seen before anyone
     names it. (12-16-26)

148. **All five kinds of member have it:** lead, Contact, client, partner
     and funder, each with the fields of the records it links to (LF8).
     Replaces ruling 143. Doug: "b". (12-16-26)

149. **Conditions nest inside a group,** in sets joined by "all of" or "any
     of" (LF9). The outer shape of rulings 90 to 92 stays, and a saved
     group opens as one "all of". Doug: "b". (12-16-26)

150. **The list's editor chooses the whole column set and its order** (LF10),
     any column but the name; every viewer sees the same set and cannot hide
     a column. Doug: "b". (12-16-26)

151. **The mailing service is left out** (LF11): it keeps receiving the email
     address, first name, last name and lead code, never a list's added
     fields. Doug: "a". (12-16-26)

---

## Requirements — the Campaign Management application

Numbered CM-1 onward so they are never confused with rulings 1–27. Gathered
one question per turn on 10-14-26, in DETAIL mode; everything here was
stated by Doug.

### Doug's requirements (10-14-26)

Numbered CM-1 onward so they are never confused with rulings 1–27.

- **CM-1. The Marketing Admin Team creates and runs campaigns.** The same
  team that works Submission Admin and Event Administration and signs a
  postcard run under ruling 13. No new team.
- **CM-2. A campaign names one or more associated partners.**
- **CM-3. The campaign kinds are postcard, email, SMS, call and social
  media** (Meta, YouTube and the like). SMS and social media were added by
  Doug to the three kinds the walk produced.
- **CM-4. A form that receives a campaign link looks up the campaign's
  partner or partners and, by that form's own logic, relates them to the
  records it creates.** Nothing about a partner rides in the link; the
  campaign is the source of the partner at delivery.
- **CM-5. Every partner's Overview has a Campaigns tab** listing the
  campaigns that partner sponsors.
- **CM-6. A campaign can be linked to events**, so a campaign that
  advertises events ties every registration made through its link to the
  campaign and to the campaign's partners.
- **CM-7. What a link is** (a strawman Doug adopted as written): a link is
  created inside a campaign by a marketing user, has its own name, and
  points at one destination. The destinations are any of the five public
  intake forms, the public workshops-and-webinars programme page, or one
  event's own page. A campaign has any number of links, each counted on
  its own. A link to the programme page carries the campaign through to
  whichever event registration the visitor makes from it. The postcard
  campaign has exactly one link, pointing at the landing page, and each
  card's code is that link plus the card's own prospect token.
- **CM-8. A campaign link is a short address of its own that the
  application resolves** to the destination and stamps with the campaign
  as it sends the visitor on, never the CRM id in the open. Accepted with
  it, as the behaviours the short address exists for: the destination can
  be corrected after the link is published; a link can be retired, and a
  retired link still opens its destination with the response marked late;
  the QR code is generated by the application from the short address.
- **CM-9. The numbers are split by who changes them.** The campaign's own
  page shows what the application's records know, fixed and the same on
  every chapter: a row per link with visits and submissions by form, the
  campaign totals, the latest responses with a way through to each record,
  and for a postcard campaign the pieces mailed, the undeliverable returns
  and the scans. Conversion down the funnel (Candidate, Client, read from
  the engagement; registered and attended for an event campaign) and any
  comparison between campaigns are Analytics: a dashboard scoped to the
  campaign, plus whatever cross-campaign pages the Analytics administrators
  author.
- **CM-10. Its own portal tile**, gated to the Marketing Admin Team, in the
  house shape: a grid of campaigns with status and kind, and a record page
  per campaign that opens in its own stable browser tab, with Overview,
  Links, Responses and Analytics tabs; the partners and events a campaign
  is tied to are on its Overview.
- **CM-11. The word on the screen is Campaign.** Accepted with it: the tile
  is *Campaign Management*, beside Client, Partner and Funder Management;
  in this application a Constant Contact send is a **notice**, never a
  campaign, so the mailing plan's unbuilt Phase D button *Link a campaign*
  is built as *Link a notice*.

---

## The two tables the rulings refer to

Ruling 10 says the eight names and three bands of Doug's 2026-09-02 diagram
stand; this is that ladder with the meanings the rulings gave each rung. The
walk is the record of how each of the seven sources moves through it, as
settled on 2026-10-13/14. Rung 1's stored name is build plan question 3.

### The ladder as it stands (Doug's names, 2026-09-02; meanings per the rulings)

| # | Band | Rung | Meaning now | Evidence that puts a record here |
|---|---|---|---|---|
| 1 | Prospect Marketing | Unqualified (**working name: Unverified**, Claude's) | Known to exist; fit not yet verified | A list row at import |
| 2 | Prospect Marketing | Qualified | Verified fit only (ruling 10) | The outside filter's verdict (filings); a staff review (lists) |
| — | Prospect Marketing | Active Prospect | Membership in a running campaign, not a rung (ruling 10) | Selected by a campaign run |
| 3 | Lead Marketing | Lead | Explored a service | A QR scan; a call where interest was shown |
| 4 | Lead Marketing | Warm Lead | Asked the chapter for something and gave their details to get it (ruling 17) | A webinar registration; an information request; an inbound info@ email |
| 5 | Lead Marketing | Opportunity | Consumed a service, not mentoring | Attendance recorded |
| 6 | Lead Marketing | Candidate | Asked for mentoring; no session yet | An engagement exists (read from the engagement) |
| 7 | Client Management | Client | Active mentoring | An engagement with a completed session (read from the engagement) |

The rung lives on the prospect record until promotion and on the Company or
Contact typed Prospect after it (ruling 21); Candidate and Client are read
from the engagement, never stored a second time (2026-09-01 working position,
confirmed by the walk).

**Side exits in use:** Already known (ruling 12) · Unqualified-as-reject, the
fit failure, which the split in ruling 10 moved off the ladder · Do Not Contact
· Undeliverable (kills the address, ruling 15) · Declined (ruling 20) · Stale
(the silent majority after a set period; the re-entry point if a second-card
campaign is ever built).

### The walk, source by source

| Source | Enters at | Record created at entry | Campaigns that can select it | Rungs reachable | Side exits seen |
|---|---|---|---|---|---|
| 1. State filings | Qualified (ruling 11) | Prospect record (ruling 21) | Postcard | Lead (scan) → Warm Lead (Info Request) / Candidate (Request a Mentor) → Client | Already known, Undeliverable, Stale |
| 2. Purchased / partner lists | Unverified → Qualified by review (ruling 18) | Prospect record; Company or Contact typed Prospect if a domain or email arrived with the row | Postcard (no opt-in), email (opt-in), call (phone) | As filings, plus Lead by call | Already known, Unqualified, Declined, Stale |
| 3. Webinar registrants / attendees | Warm Lead | Contact typed Prospect, as today; a prospect record for a named business with no domain | Email (if opted in) | Opportunity (attendance) → Candidate → Client | — |
| 4. Inbound info@ / Info Request | Warm Lead (ruling 17) | Contact typed Prospect, as today | Email (if opted in) | Candidate → Client | — |
| 5. Partner referrals | Candidate via the partner link (as today); a supplied file enters as source 2 (ruling 23) | As today | — | — | — |
| 6. Mentor / client / walk-up referrals | Wherever the door they use puts them (ruling 24) | As today | — | — | — |
| 7. Dormant clients | Never re-enters (ruling 25) | None — campaign selection over Client records | Email, call | — | — |

Opportunity is reachable only from the webinar source, which is correct: no
other source consumes a service before mentoring.

---

## Revision control

| Field | Value |
|---|---|
| Document | Prospect Marketing — rulings |
| Version | 1.60 |
| Last Updated | 12-31-26 14:16 |
| Prepared by | Claude (Claude Code), for D. Bower |
| Source | `history/prospect-marketing-plan.md` v0.6 (10-14-26 21:55), sections *Doug's rulings (2026-08-11)*, *Doug's rulings (2026-10-13 and 2026-10-14)*, *The ladder as it stands*, *The walk, source by source*, *Doug's requirements (10-14-26)* |

### Change log

| Rev | Date (MM-DD-YY HH:MM) | Author | Change |
|---|---|---|---|
| 1.61 | 12-31-26 16:17 | Claude (Claude Code, finishing session 155) | Ruling 140 inserted: a marketer may enter one lead by hand (#155; Doug's approval of 12-29-26). It settles the drafted last sentence of ruling 48 and changes rulings 23 and 24. Rulings 141 to 151 were recorded first, in revision 1.60; 140 was kept for this. |
| 1.60 | 12-31-26 14:16 | Claude (Claude Code, finishing session 141) | Rulings 141 to 151 appended: marketing lists by any field (LF1 to LF11 of `prds/141-list-contact-fields-plan.md`, #141); 142 replaces 63 where *Campaign list query* is on. 140 is kept for #155. |
| 1.59 | 12-14-26 03:02 | Claude (Claude Code) | Ruling 139 appended: the grid standard replaces the Calls tab's campaign picker and count line (ruling 116) and the Lists screens' search, chips, Columns, rows per page and pagers (ruling 132) with the one toolbar and Filter panel. |
| 1.58 | 12-14-26 01:22 | Claude (Claude Code) | Ruling 138 appended: the grid standard (GS1 to GS11) replaces ruling 113's counts across the top and its short filter row on the Leads tab; Level and Replied are filters; the list scrolls. |
| 1.57 | 12-09-26 01:51 | Claude (Claude Code) | Ruling 137 appended: Member counts like Mentor in rulings 21 and 37 (Doug's "a", #102). |
| 1.56 | 12-04-26 11:26 | Claude (Claude Code) | Ruling 136 appended: closed engagements are backfilled with their close date from the CRM's status-change notes (Doug's "a"). |
| 1.55 | 12-04-26 11:15 | Claude (Claude Code) | Ruling 135 appended: the retired lead-model options and fields are removed from each CRM after a zero count (Doug's "a"). Revision table brought up to date (read 1.52). |
| 1.54 | 12-04-26 10:45 | Claude (Claude Code) | Ruling 134 appended: New code moves into an Other actions menu on the contact's record page, in a pop-up (Doug's "a"). |
| 1.53 | 11-04-26 12:36 | Claude (Claude Code) | Ruling 133 appended: personal outreach is for staff with a real chapter mailbox; the switch goes on with the ruling-120 fallback untested (Doug's "1", after the M5 live pass). |
| 1.52 | 10-27-26 19:15 | Claude (Claude Code) | Rulings 129–132 appended: the Lists tab redesigned as a list view with preview, with Edit and View as separate screens (replaces ruling 98); View in its own browser tab (amends ruling 89); dynamic list counts kept current; the four screens approved as drawn (Doug, 10-27-26). The revision-control table's version corrected from 1.48. |
| 1.51 | 10-25-26 23:20 | Claude (Claude Code) | Ruling 128 appended: the lead's page gets the full email composer, shared with the session tools (Doug's "Full email composer", M5 plan approval). |
| 1.50 | 10-25-26 18:52 | Claude (Claude Code) | Ruling 127 appended: an undone import's leads deleted under the org-wide key, the API role gains delete on the lead record (Doug's "1", M4 plan approval). |
| 1.49 | 10-25-26 11:13 | Claude (Claude Code) | Ruling 126 appended: the lead code's D2 next, D3's pieces inside § 7e's steps M2, M7 and M10 (Doug's "a"). Header revision corrected from 1.47. |
| 1.48 | 10-23-26 03:53 | Claude (Claude Code) | Rulings 117–125 appended: build plan § 7e.12's nine Drafts, approved as recommended — six as drafted, Drafts 4, 6 and 7 as Claude's recommended change (Doug, 10-23-26). |
| 1.47 | 10-23-26 01:20 | Claude (Claude Code) | Rulings 114–116 appended: Calls — callers from other teams see only the Calls tab; Calls holds campaign call lists only; the Calls layout (Doug, 10-23-26). |
| 1.46 | 10-23-26 01:08 | Claude (Claude Code) | Rulings 103–113 appended: Leads and Review — Review its own tab; a lead stays a lead until the owner responds; the five-level qualification ladder (refines 42); system placement, manual override, forward only; personal email to Contactable and Referred leads (amends 19); outreach by an assigned Marketing Admin Team member; the sync recognises lead addresses; Review as a two-mode research queue; import templates carry the qualifying judgement (replaces 18, generalises 53); no ruling numbers on screens; the Leads layout (Doug, 10-23-26). |
| 1.45 | 10-23-26 00:12 | Claude (Claude Code) | Rulings 99–102 appended: the Campaigns tab — lists only, the progress strip and six tabs, the flat grid with Event, Partners and Funders, the short + New campaign (Doug, 10-23-26). |
| 1.44 | 10-23-26 00:05 | Claude (Claude Code) | Rulings 89–98 appended: one page with six tabs; Include / Leave out replaces steps (changes ruling 62); static and dynamic in Doug's words; exceptions via static exclusion lists (replaces ruling 65); kind fixed at creation; static lists filled inside the list; one kept-current Constant Contact list per list; the send report in this redesign; event promotion by one campaign per channel with an event roll-up; the list page layout (Doug, 10-22-26 22:53 to 10-23-26 00:00). |
| 1.43 | 10-22-26 22:50 | Claude (Claude Code) | Rulings 79–88 appended: the import tool — shared templates, Excel, closest-template recognition, mapping with four fixes, a preview that is also the rehearsal, fill-empty on repeat leads, Company and Contact left alone, *Show these leads*, undo for untouched new leads, import on the Imports tab only (Doug, 22:13–22:46). |
| 1.42 | 10-22-26 12:48 | Claude (Claude Code) | Ruling 78 appended: the Marketing Admin Role reads every User, so a campaign can be handed to a colleague (Doug's "a"). Revision-control table's Version and Last Updated brought up to this revision. |
| 1.41 | 10-22-26 12:40 | Claude (Claude Code) | Ruling 77 appended: the lead code's field rules stay on the Marketing Admin Role only; the fields stay off every layout (Doug's "a"). |
| 1.40 | 10-22-26 12:07 | Claude (Claude Code) | Ruling 76 appended: any Marketing Admin Team member may change a campaign's owner through an Owner picker on the Overview (Doug's "a"). Header revision line corrected from 1.36 to match the table. |
| 1.39 | 10-22-26 01:35 | Claude (Claude Code) | Ruling 75 appended: the per-form prefill table (build plan § 7d.4) approved as written (Doug: "confirm the six as written"). |
| 1.38 | 10-22-26 01:34 | Claude (Claude Code) | Ruling 74 appended: the lead code lives in two CRM fields (Doug's "a" to build plan § 9 question 20). |
| 1.37 | 10-22-26 01:30 | Claude (Claude Code) | Rulings 71–73 appended: every link to a known person carries the lead identifier after the campaign link; the identifier belongs to the person (Doug's "Option 1"); each form decides its prefill and every form attributes to the lead. |
| 1.36 | 10-21-26 22:44 | Claude (Claude Code) | Ruling 70 appended: an engagement's close date is stamped when it closes (Doug's "a"). |
| 1.35 | 10-20-26 23:01 | Claude (Claude Code) | Ruling 69 appended: the Marketing Admin Role gains stream all on campaigns and leads (Doug's "a", found on the 521 investigation). |
| 1.34 | 10-20-26 17:56 | Claude (Claude Code) | Ruling 68 appended: ruling 14 applies to leads only (Doug's "a" to build plan § 9 question 19). |
| 1.33 | 10-20-26 17:49 | Claude (Claude Code) | Ruling 67 appended: a funder carries a status (Doug's "b" to build plan § 9 question 18, against the recommendation). |
| 1.32 | 10-20-26 17:47 | Claude (Claude Code) | Ruling 66 appended: a lead carries an industry (Doug's "a" to build plan § 9 question 17). |
| 1.31 | 10-20-26 15:50 | Claude (Claude Code) | Ruling 65 appended: a hand edit on a dynamic list becomes a standing include/exclude entry (Doug's "a"). Campaign-audience rulings 58–65 complete. |
| 1.30 | 10-20-26 15:48 | Claude (Claude Code) | Ruling 64 appended: named reusable lists on a Lists tab; a campaign picks its list (Doug's "b"). |
| 1.29 | 10-20-26 15:33 | Claude (Claude Code) | Ruling 63 appended: list-step fields come from a per-type curated list editable at `/setup` (Doug's "c"). |
| 1.28 | 10-20-26 15:29 | Claude (Claude Code) | Rulings 61 and 62 appended: static and dynamic lists both supported; a list is an ordered recipe of steps (Doug's "yes to both"). |
| 1.27 | 10-20-26 15:13 | Claude (Claude Code) | Ruling 60 appended: a campaign targeting contacts names the contact types it reaches (Doug's "b"). |
| 1.26 | 10-20-26 15:08 | Claude (Claude Code) | Ruling 59 appended: a campaign reaches the primary contact unless staff tick "Include every contact on the record" (Doug's "c"). |
| 1.25 | 10-20-26 15:02 | Claude (Claude Code) | Ruling 58 appended: a campaign may target leads, clients, partners, funders, contacts, or any combination (Doug's first decision on campaign audiences). Revision table's Version and Last Updated brought up to date (they read 1.21). |
| 1.24 | 10-20-26 14:36 | Claude (Claude Code) | Ruling 57 appended: a campaign names its funders, like its partners (Doug's "a"). |
| 1.23 | 10-20-26 01:16 | Claude (Claude Code) | Ruling 56 appended: the lead screens stay inside the Campaign Management tile (Doug's "a" to build plan § 9 question 12), with his new requirement for the Leads and Review grids quoted. |
| 1.22 | 10-20-26 01:08 | Claude (Claude Code) | Ruling 55 appended: social media is one campaign kind with a Platform field (Doug's "a" to build plan § 9 question 10). |
| 1.21 | 10-19-26 12:23 | Claude (Claude Code) | Ruling 54 appended: the Marketing Admin Team reads every Company, read only (Doug's "a"). |
| 1.20 | 10-19-26 11:20 | Claude (Claude Code) | Ruling 53 appended: a state filing with a website or an email enters Qualified (Doug's "a"). |
| 1.19 | 10-19-26 11:13 | Claude (Claude Code) | Ruling 52 appended: a business lead converts to a Company and its Contact, even without a website (Doug's "a"). |
| 1.18 | 10-19-26 11:10 | Claude (Claude Code) | Ruling 51 appended: a scan alone changes no status (Doug's "a" to build plan § 7a.2's last draft, at the start of the lead-model code session). |
| 1.17 | 10-19-26 10:49 | Claude (Claude Code) | Ruling 50 appended: build plan § 7a.2's four CRM-facing drafts approved as written (Doug's "a"). |
| 1.16 | 10-19-26 10:44 | Claude (Claude Code) | Ruling 49 appended: a lead's status is a new field `leadStatus` (Doug's "b", lead-model CRM handoff session). |
| 1.15 | 10-19-26 01:22 | Claude (Claude Code) | Ruling 48 appended: every new record from a public form has a lead behind it, Converted at once (Doug's "b" to build plan § 9 question 16, the session's revised recommendation). |
| 1.14 | 10-19-26 01:21 | Claude (Claude Code) | Ruling 47 appended: a call marked Interested converts the lead only with an email or a website (Doug's "a" to build plan § 9 question 15). |
| 1.13 | 10-19-26 01:20 | Claude (Claude Code) | Ruling 46 appended: "converted" means a lead became a Prospect; the win is "became a client, partner or funder" (Doug's "a" to build plan § 9 question 14). |
| 1.12 | 10-19-26 01:09 | Claude (Claude Code) | Ruling 45 appended: the lead-model rework changes the stored values, not only the labels (Doug's "a" to build plan § 9 question 13). |
| 1.11 | 10-18-26 23:16 | Claude (Cowork) | Rulings 41–44 appended: the lead model — Lead for every record from outside, "door" retired (41); Unqualified / Qualified / Disqualified, Prospect at contact (42); Company or Contact created only at first contact (43, Doug's "1"); campaigns may select Unqualified leads (44, Doug's "1"). The ladder table and the walk above are left as recorded; build plan v0.8 § 7a carries the new ladder. |
| 1.10 | 10-18-26 11:20 | Claude (Claude Code) | Ruling 40 appended: app-written campaign fields are not Read-only; a field rule keeps staff off them (Doug's "a", Phase 4 pass finding). |
| 1.9 | 10-18-26 02:00 | Claude (Claude Code) | Ruling 39 appended: the text's wording is a campaign field in the CRM (Doug's "a"), with the follow-on details decided. |
| 1.8 | 10-18-26 01:55 | Claude (Claude Code) | Ruling 38 appended: the application sends text-message campaigns itself (Doug's "b" to build plan § 9 question 11, against the recommendation). |
| 1.7 | 10-18-26 00:16 | Claude (Claude Code) | Ruling 37 appended: no rung evidence on a record already holding a relationship type (Doug's "a", Phase 2 live pass finding). |
| 1.6 | 10-18-26 00:14 | Claude (Claude Code) | Ruling 36 appended: callers are the campaign's teams, acting as themselves; the Mentor Role gains COutreachTouch read/edit and CProspect read (Doug's "a" to build plan § 9 question 6, at the start of the Phase 3 build). |
| 1.5 | 10-17-26 22:50 | Claude (Claude Code) | Ruling 35 appended: "Outreach Campaign" as the CRM label (Doug's "rename ours", Phase 2 live pass B8). |
| 1.4 | 10-17-26 01:54 | Claude (Claude Code) | Ruling 34 appended: the information request door creates its company typed `Prospect` (Doug's "A" to build plan § 9 question 7, at the start of the Phase 2 build). |
| 1.3 | 10-15-26 02:16 | Claude (Claude Code) | Ruling 33 appended: the import's Company and Contact writes run under the intake API client (Doug's "a" at the start of the Phase 1 build). |
| 1.2 | 10-15-26 00:02 | Claude (Claude Code) | Ruling 32 appended: the ruling-27 reverse link on the campaign is `attributedPartnerProfiles` (Doug's "1" to the handoff's item (a)). |
| 1.1 | 10-14-26 22:42 | Claude (Claude Code) | Rulings 28–31 appended: Doug's answers to build plan § 9 questions 1, 3, 8 and 9 (custom entities; `Unverified`; multiple referring partners on an engagement; links in the application database). |
| 1.0 | 10-14-26 22:25 | Claude (Claude Code) | Created when the arc was consolidated into `prds/prospect-marketing/` (Doug's ruling, 10-14-26: a directory on the chapter-network pattern). Rulings 1–27, CM-1 to CM-11 and the two tables copied verbatim from the process plan; no ruling changed. |
