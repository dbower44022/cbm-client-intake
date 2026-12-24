"""The Ambassador Program's fixed words and CRM names
(prds/Ambassador Program/ambassador-program-prd.md; decisions AM1 to AM7).

Every stored value here is CRM data, not page wording: it never carries the
organization's name or acronym, so one value serves every chapter. The page
draws its own labels, with ``{{abbr}}``, from ``ACTIVITY_LABELS``.
"""

from __future__ import annotations

# --- CRM record types and links -------------------------------------------------

ACTIVITY = "CAmbassadorActivity"
CONTACT = "Contact"
ACCOUNT = "Account"
SESSION = "CSession"
ENGAGEMENT = "CEngagement"
PARTNER = "CPartnerProfile"
SPONSOR = "CSponsorProfile"
MENTOR = "CMentorProfile"

#: Referred by (PRD § 7.2). On Contact the link is typed unprefixed and stored
#: with EspoCRM's ``c`` prefix; on the custom record types it is stored as typed.
CONTACT_REFERRED_BY = "cReferredBy"
REFERRED_BY = "referredBy"

#: The session type every count of sessions ignores (PRD § 4.3). The value
#: itself lives in ``core/session_kinds.py``, which the counting code imports.
from core.session_kinds import AMBASSADOR_SESSION_TYPE  # noqa: E402

LEAD_SOURCE = "Ambassador referral"

# --- the six activities (PRD § 3.3) -------------------------------------------

LIKED = "Liked or shared a post"
REFERRED = "Referred someone"
INVITED = "Invited someone to an event"
INTRODUCTION = "Made a community introduction"
REPRESENTED = "Represented us at an event"
SUCCESS_STORY = "Identified a success story"

ACTIVITY_TYPES: tuple[str, ...] = (LIKED, REFERRED, INVITED, INTRODUCTION, REPRESENTED,
                                   SUCCESS_STORY)

#: What the mentor reads on the six buttons ({{abbr}} filled on the page).
ACTIVITY_LABELS: dict[str, str] = {
    LIKED: "I liked or shared a {{abbr}} post",
    REFERRED: "I referred someone to {{abbr}}",
    INVITED: "I invited someone to an event",
    INTRODUCTION: "I made a community introduction",
    REPRESENTED: "I represented {{abbr}} at an event",
    SUCCESS_STORY: "I identified a success story",
}

#: Activities with no contact block (PRD § 3.2 question 3).
NO_CONTACT = frozenset({LIKED})
#: Activities whose contact block must name someone.
CONTACT_REQUIRED = frozenset({REFERRED})

# --- which social media platform (rulings AP1 to AP7, Doug 12-13-26) ----------

#: The two fields a post report carries, on CAmbassadorActivity (stored as
#: typed: a field on a C-entity takes no prefix). The page offers them only
#: when the CRM's own metadata holds both; the options shown are the CRM's.
PLATFORMS_FIELD = "socialPlatforms"
PLATFORM_OTHER_FIELD = "socialPlatformOther"
#: The one activity that asks for platforms.
PLATFORM_ACTIVITY = LIKED
#: The option that opens the "Which one?" box.
PLATFORM_OTHER = "Other"
PLATFORM_OTHER_MAX = 100
PLATFORM_MISSING = "Tick at least one social media platform."
PLATFORM_OTHER_MISSING = "You ticked Other. Type the platform's name under \"Which one?\""

# --- the ZIP code (ruling AP8, Doug 12-13-26) -----------------------------------
# "A lot of our analytics and funding are driven by geography."

#: A short text field on CAmbassadorActivity, offered on every activity but
#: the post activity, and only when the CRM's metadata holds the field.
ZIP_FIELD = "zipCode"
ZIP_NO_ACTIVITY = LIKED
#: What the box is called on screen: one word on every activity (Doug,
#: 12-13-26 23:41). What the number means (the person's or business's; the
#: event's for REPRESENTED) is in the guide and the course, not on the page.
#: The dict says which STORED activity values take the box.
ZIP_LABEL = "Zipcode"
ZIP_LABELS: dict[str, str] = {a: ZIP_LABEL for a in ACTIVITY_TYPES if a != ZIP_NO_ACTIVITY}
#: The event's ZIP code is never copied to a person or a company.
ZIP_NOT_COPIED = frozenset({REPRESENTED})
ZIP_INVALID = ("Enter the Zipcode as five digits, such as 44113, or as five digits, "
               "a hyphen and four digits, such as 44113-1234.")
#: Where a ZIP code is null-filled on the records a report creates or matches.
CONTACT_ZIP = "addressPostalCode"
COMPANY_ZIP = "billingAddressPostalCode"

# --- an event and a success story (topic 172 item 3, Doug's option B, 12-24-26) ----

#: Five fields on CAmbassadorActivity (crm-plans/ambassador-forms.json), each
#: asked for only when the CRM's metadata holds it.
EVENT_NAME = "eventName"
EVENT_HOST = "eventHost"
PEOPLE_REACHED = "peopleReached"
STORY_TEXT = "storyText"
STORY_CONSENT = "storyConsent"
EVENT_FIELDS: tuple[str, ...] = (EVENT_NAME, EVENT_HOST, PEOPLE_REACHED)
STORY_FIELDS: tuple[str, ...] = (STORY_TEXT, STORY_CONSENT)
FORM_FIELDS: tuple[str, ...] = EVENT_FIELDS + STORY_FIELDS
#: The CRM field types each answer can be stored in.
FORM_FIELD_TYPES: dict[str, str] = {EVENT_NAME: "varchar", EVENT_HOST: "varchar",
                                    PEOPLE_REACHED: "int", STORY_TEXT: "text",
                                    STORY_CONSENT: "enum"}
#: The plan's own limits: characters, and for the people a number. A CRM with
#: a smaller limit wins (``forms.limits_of``).
FORM_LIMITS: dict[str, int] = {EVENT_NAME: 255, EVENT_HOST: 255, PEOPLE_REACHED: 100000,
                               STORY_TEXT: 4000}
#: The one option that is an agreement. Any other value, and no value, is not.
CONSENT_YES = "Yes"
CONSENT_NO = "No"
CONSENT_NOT_ASKED = "Not asked"
#: How each answer is named: on screen, in a message and in a note.
FORM_LABELS: dict[str, str] = {
    EVENT_NAME: "Event name",
    EVENT_HOST: "Who held it",
    PEOPLE_REACHED: "About how many people did you speak to?",
    STORY_TEXT: "What happened?",
    STORY_CONSENT: "Have they agreed that we may share it?",
}
EVENT_MISSING = "Type the event's name."
STORY_MISSING = "Say what happened, in a few sentences."
CONSENT_MISSING = ("Answer \"Have they agreed that we may share it?\". Choose Not asked if you "
                   "do not know.")
PEOPLE_INVALID = ("Enter the number of people in digits, such as 40, or leave the box empty.")
CONSENT_INVALID = ("Answer \"Have they agreed that we may share it?\" with one of the "
                   "choices shown.")
#: While the CRM lacks the field, the note asks for the event or the story.
EVENT_NOTE_HELP = ("Say which event it was, who held it and about how many people you spoke to. "
                   "Keep client details and confidential mentoring information out of this form.")
STORY_NOTE_HELP = ("Say what happened in a few sentences, and whether they have agreed that we "
                   "may share it. Leave out anything said in confidence in a mentoring session.")
EVENT_NOTE_MISSING = "Say in \"Anything we should know?\" which event it was."
STORY_NOTE_MISSING = "Say in \"Anything we should know?\" what happened."
#: A story is about a client, so the form's own warning does not fit it.
STORY_CARE = ("Tell only what they would be glad to see shared. Leave out money, personal "
              "matters and anything said in confidence in a mentoring session.")
#: The question that opens the person block (event), and its story twin,
#: asked only while the CRM lacks the story's field.
EVENT_PERSON_ASK = "Did you meet someone we should record?"
STORY_PERSON_ASK = "Do you want to name the person or business it is about?"
EVENT_PERSON_MISSING = ("You said you met someone we should record: type their email address or "
                        "their name, or answer No.")
STORY_PERSON_MISSING = ("You said you want to name the person or business: type an email address, "
                        "a name or an organization, or answer No.")

# --- who the person is (question 4) ---------------------------------------------

POTENTIAL_CLIENT = "Potential client"
POTENTIAL_PARTNER = "Potential partner"
POTENTIAL_FUNDER = "Potential funder"
EXISTING_ORG = "Existing organization"
SOMEONE_ELSE = "Someone else"

PERSON_KINDS: tuple[str, ...] = (POTENTIAL_CLIENT, POTENTIAL_PARTNER, POTENTIAL_FUNDER,
                                 EXISTING_ORG, SOMEONE_ELSE)
PERSON_LABELS: dict[str, str] = {
    POTENTIAL_CLIENT: "A potential client",
    POTENTIAL_PARTNER: "A potential partner",
    POTENTIAL_FUNDER: "A potential funder",
    EXISTING_ORG: "From an organization we already work with",
    SOMEONE_ELSE: "Someone else",
}
REFERRAL_KINDS = frozenset({POTENTIAL_CLIENT, POTENTIAL_PARTNER, POTENTIAL_FUNDER})

# --- what the delivery found (matchStatus) --------------------------------------

M_PENDING = "Pending"
M_MATCHED = "Matched"
M_CREATED = "Created"
M_NOT_MATCHED = "Not matched"
M_MANY = "More than one match"
M_MEMBER = "Member"
M_NO_CONTACT = "No contact"
MATCH_STATUSES: tuple[str, ...] = (M_PENDING, M_MATCHED, M_CREATED, M_NOT_MATCHED, M_MANY,
                                   M_MEMBER, M_NO_CONTACT)
#: The match states that put a contact on the review list.
NEEDS_REVIEW = frozenset({M_NOT_MATCHED, M_MANY})

# --- the review list (PRD § 5.2) ------------------------------------------------

R_LINKED = "Linked"
R_CREATED = "Created"
R_DISMISSED = "Dismissed"
R_SEEN = "Seen"
REVIEW_OUTCOMES: tuple[str, ...] = ("", R_LINKED, R_CREATED, R_DISMISSED, R_SEEN)

# --- a referral's outcome -------------------------------------------------------

O_NONE = ""
O_NOT_YET = "Not yet"
O_APPLIED = "Applied"
REFERRAL_OUTCOMES: tuple[str, ...] = (O_NONE, O_NOT_YET, O_APPLIED)

# --- partner and funder Candidate statuses (PRD § 4.5) -------------------------

#: A referred partner's profile starts as the partner form's own inbound value.
PARTNER_STATUS_FIELD = "partnershipStatus"
PARTNER_CANDIDATE = "Candidate"
#: A referred funder starts Prospective, the funder status (ruling 67) that
#: means "being approached" — no new value is needed on the CRM.
SPONSOR_STATUS_FIELD = "funderStatus"
SPONSOR_CANDIDATE = "Prospective"

#: Where each kind of organisation keeps its links (from sessions/config.py).
PARTNER_COMPANY = "partnerCompanyId"
SPONSOR_COMPANY = "sponsorCompanyId"
PARTNER_CONTACTS = "contacts"
SPONSOR_CONTACTS = "sponsorContacts"
ENGAGEMENT_CONTACTS = "engagementContacts"
PARTNER_MANAGER = "partnerManagerId"
SPONSOR_MANAGER = "cBMSponsorManagerId"
PARTNER_PRIMARY = "primaryPartnercontactId"
SPONSOR_PRIMARY = "sponsorContactId"
PARTNER_SESSION_FK = "partnerSessionId"
SPONSOR_SESSION_FK = "sponsorProfileId"
ENGAGEMENT_SESSION_FK = "engagementId"
ATTENDEE_LINK = "sessionAttendees"

#: The domain team each new referred profile is stamped with.
PARTNER_TEAM_SETTING = "partner_team_name"
SPONSOR_TEAM_SETTING = "sponsor_team_name"

#: A slow first delivery: the web tries once inline, then leaves the row to
#: the worker, which waits this long before claiming it.
INLINE_LEASE_SECONDS = 300

#: Engagement statuses that make an engagement a client's "current" one
#: (the Client Administration set, ruling 2026-09-29).
CURRENT_ENGAGEMENT_STATUSES = ("Active", "Assigned", "Pending Acceptance", "On-Hold")

APP = "Ambassador Activity"
