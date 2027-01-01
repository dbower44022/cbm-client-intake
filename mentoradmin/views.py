"""The mentor profile's designed View screen (UI-STANDARDS.md UI-25; behind
UI_PILOT). Approved by Doug 12-13-26.

Declared with the Workspace Directories' pieces (``directory.views``) so the
field check (``scripts/check_view_fields.py``) covers it, but built here: a
mentor's screen reads two records (the mentor profile and its linked
Contact), counts clients the way the roster does, and combines several
fields into one line (the pause, the sessions, dues, training, joining and
departure). ``build_view`` turns the record ``service.get_mentor`` returns,
with its completeness check, into the payload ``frontend/shared/viewscreen.js``
draws. Dates travel as ``{"date": …}`` parts, so the page formats them with
the shared formats (UI-32); nothing here formats a date.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any, Optional

from directory.views import (ALWAYS, BOOKKEEPING, FILLED, ViewArrangement, ViewField,
                             ViewGroup)

# Fields that live on the linked Contact (read by service.get_mentor, and
# the two personal ones by the View screen where the CRM has them).
CONTACT_FIELDS = ("emailAddress", "phoneNumber", "addressStreet", "addressCity", "addressState",
                  "addressPostalCode", "cLinkedInProfile", "cEmploymentStatus", "cBirthday", "cSpouseName")
CONTACT_EXTRAS = ("cBirthday", "cSpouseName")

# The group drawn in the header rather than as a section, as three columns:
# each field's column and the few words that say what a bare value is.
HEADER_GROUP = "How to reach them"
HEADER_LAYOUT = {
    "cbmEmail": (1, "Chapter"), "emailAddress": (1, "Personal"), "phoneNumber": (1, None),
    "cLinkedInProfile": (1, None), "address": (2, None), "cBirthday": (2, "Birthday"),
    "cSpouseName": (2, "Spouse"), "description": (3, None),
}

# The mentor's active clients as the application counts them (service's
# clientCounts), not a CRM field.
ACTIVE_CLIENTS = "activeClients"
PREFERENCES_GROUP = "Client Preferences"
SETTINGS_GROUP = "Mentor Settings"

MENTOR_VIEW = ViewArrangement(
    entity="CMentorProfile",
    status_field="mentorStatus",
    facts=("mentorType", "maximumClientCapacity", "acceptingNewClients"),
    details=True,
    groups=(
        # Drawn in the header as three columns with almost no labels (Doug,
        # 12-13-26: everything about the mentor at a glance): how to reach
        # them; home address, birthday and spouse; personal interests.
        ViewGroup(HEADER_GROUP, (
            ViewField("cbmEmail", "Chapter email", ALWAYS, "email"),
            ViewField("emailAddress", "Personal email", ALWAYS, "email"),
            ViewField("phoneNumber", "Phone", ALWAYS, "phone"),
            ViewField("cLinkedInProfile", "LinkedIn profile", FILLED, "url"),
            ViewField("address", "Home address", FILLED, "address"),
            ViewField("cBirthday", "Birthday", FILLED, "birthday"),
            ViewField("cSpouseName", "Spouse", FILLED),
            ViewField("description", "Personal interests", FILLED, "longtext"),
        )),
        # Doug, 12-25-26 (#173): these eight and nothing else, the counts as
        # two plain numbers.
        ViewGroup("Mentor Status", (
            ViewField("mentorStatus", "Status", ALWAYS, "enum"),
            ViewField("mentorType", "Type", ALWAYS, "enum"),
            ViewField("acceptingNewClients", "Accepting new clients", ALWAYS, "bool"),
            ViewField(ACTIVE_CLIENTS, "Active clients", ALWAYS, "clients"),
            ViewField("maximumClientCapacity", "Max active clients", ALWAYS, "clients"),
            ViewField("lastClientAssignedDate", "Last client assigned", ALWAYS, "parts"),
            ViewField("mentorPauseStartDate", "Pause date", ALWAYS, "parts",
                      parts=(("mentorPauseStartDate", "start"), ("mentorPauseEndDate", "end"))),
            ViewField("mentorStatusNotes", "Status notes", ALWAYS, "longtext"),
        )),
        # Always shown, so a mentor who has said nothing reads "Not set" and
        # staff know where to look (#173).
        ViewGroup(PREFERENCES_GROUP, (
            ViewField("mentorBusinessStagePref", "Preferred stages", ALWAYS, "multi"),
            # What the mentor wrote in My Profile for the Client Administration
            # team (Doug, 12-13-26): plain text, its line breaks kept. This
            # screen is staff's alone (Mentor Administration, and Client
            # Administration's mentor pop-up).
            ViewField("clientPreferences", "Client preference notes", ALWAYS, "longtext"),
        )),
        ViewGroup("Expertise", (
            ViewField("areaOfExpertise", "Areas of expertise", ALWAYS, "multi"),
            ViewField("industryExperience", "Industry experience", ALWAYS, "multi"),
            ViewField("mentoringFocusAreas", "Mentoring focus areas", FILLED, "multi"),
            ViewField("industrySector", "Industry sector", FILLED, "enum"),
            ViewField("yearsOfExperience", "Years of experience", FILLED),
            ViewField("fluentLanguages", "Fluent languages", FILLED, "multi"),
            ViewField("mentorTitle", "Title", FILLED),
            ViewField("boardPosition", "Board position", FILLED),
        )),
        ViewGroup("Joining and compliance", (
            ViewField("mentorStartDate", "Joined", ALWAYS, "parts"),
            ViewField("ethicsAgreementAccepted", "Agreements", ALWAYS, "parts",
                      parts=(("ethicsAgreementAccepted", "Ethics agreement"),
                             ("ethicsAgreementAcceptanceDateTime", "accepted on"),
                             ("termsAccepted", "Terms"), ("mentorCodeAccepted", "Mentor code"))),
            ViewField("trainingCompleted", "Training", ALWAYS, "parts",
                      parts=(("trainingCompleted", "completed"), ("trainingCompletionDate", "on"))),
            ViewField("duesStatus", "Dues", ALWAYS, "parts",
                      parts=(("duesStatus", "status"), ("duesPaymentDate", "paid"), ("duesRenewalDate", "renews"))),
            ViewField("recordStatus", "Record check", ALWAYS, "parts"),
            ViewField("publicProfile", "Public profile", ALWAYS, "bool"),
            ViewField("backgroundCheckCompleted", "Background check", FILLED, "parts",
                      parts=(("backgroundCheckCompleted", "done"), ("backgroundCheckDate", "on"))),
            ViewField("cEmploymentStatus", "Employment status", FILLED, "enum"),
            ViewField("howDidYouHearAboutCBM", "How they heard about us", FILLED, "enum"),
            ViewField("felonyConfiction", "Felony conviction", FILLED, "flag"),
            ViewField("onboardingNotes", "Onboarding notes", FILLED, "longtext"),
        )),
        ViewGroup("Application outcome", (
            ViewField("declinedReason", "Declined reason", FILLED, "multi"),
            ViewField("rejectionReason", "Rejection reason", FILLED, "enum"),
        )),
        ViewGroup("Departure", (
            ViewField("departureDate", "Departed", FILLED, "parts",
                      parts=(("departureDate", "on"), ("departureReason", "because"))),
        )),
        ViewGroup("About them", (
            ViewField("aboutMentor", "About the mentor", FILLED, "longtext"),
            ViewField("mentorProfessionalBio", "Professional bio", FILLED, "longtext"),
            ViewField("mentorSummary", "Summary", FILLED, "longtext"),
            ViewField("mentoringSkills", "Mentoring skills", FILLED, "longtext"),
            ViewField("mentoringWhyInterested", "Why interested in mentoring", FILLED, "longtext"),
        ), long=True),
        ViewGroup("Files", (
            ViewField("resumeUpload", "Résumé", FILLED, "file"),
        )),
        ViewGroup(SETTINGS_GROUP, (
            ViewField("preferredMeetingProvider", "Meeting provider", FILLED, "enum"),
            ViewField("zoomPersonalLink", "Zoom personal room", FILLED, "url"),
        )),
        ViewGroup("Record", (
            ViewField("totalLifetimeSessions", "Sessions", FILLED, "parts",
                      parts=(("totalLifetimeSessions", "lifetime"), ("totalSessionsLast30Days", "last 30 days"),
                             ("totalMentoringHours", "hours"))),
            ViewField("contactRecord", "Contact", FILLED, "link", href="/directory/contacts/record/{id}"),
            ViewField("assignedUser", "Login", FILLED, "user"),
        ) + BOOKKEEPING.fields),
    ),
    left_out=(
        ("name", "the header's title"),
        ("profilePhoto", "the header's photo"),
        ("personalEmail", "a mirror of the Contact's email, shown from the Contact"),
        ("contactPhone", "a mirror of the Contact's phone, shown from the Contact"),
        ("contactStreet", "a mirror of the Contact's address, shown from the Contact"),
        ("contactCity", "a mirror of the Contact's address, shown from the Contact"),
        ("postalCode", "a mirror of the Contact's address, shown from the Contact"),
        ("lastName", "a mirror of the Contact's name"),
        ("availableCapacity", "computed by the CRM; the application counts clients itself"),
        ("currentActiveClients", "computed by the CRM; the application counts clients itself"),
        ("teams", "access, not information for the reader"),
        ("assignedUsers", "access, not information for the reader"),
        ("engagements1", "the clients, summed up in Active clients"),
    ),
)

# Fields the View screen reads beyond Mentor Administration's form, selected
# only where the CRM has them (feature-detected).
VIEW_EXTRAS = (
    "mentorTitle", "mentoringFocusAreas", "industrySector", "mentorBusinessStagePref",
    "mentoringSkills", "mentorSummary", "onboardingNotes", "declinedReason", "rejectionReason",
    "preferredMeetingProvider", "zoomPersonalLink", "lastClientAssignedDate", "mentorCodeAccepted",
    "ethicsAgreementAcceptanceDateTime", "resumeUploadId", "resumeUploadName", "profilePhotoId",
    "createdByName", "modifiedByName", "clientPreferences",
)


def extra_select(fdefs: dict[str, Any]) -> list[str]:
    """The extras this CRM has: a link or file field adds its Id and Name."""
    out = []
    for a in VIEW_EXTRAS:
        base = a[:-2] if a.endswith("Id") else a[:-4] if a.endswith("Name") else a
        if a in fdefs or base in fdefs or base in ("createdBy", "modifiedBy"):
            out.append(a)
    return out


def _empty(v: Any) -> bool:
    return v is None or v == "" or v == []


def _day(v: Any) -> Optional[str]:
    s = str(v or "")[:10]
    return s if len(s) == 10 else None


def _html_text(html: Any) -> str:
    from directory.viewservice import _html_text as h
    return h(html)


def _address(rec: dict[str, Any]) -> Optional[list[str]]:
    street = (rec.get("addressStreet") or "").strip()
    city = (rec.get("addressCity") or "").strip()
    tail = " ".join(x for x in ((rec.get("addressState") or "").strip(), (rec.get("addressPostalCode") or "").strip()) if x)
    lines = [l for l in street.split("\n") if l.strip()] if street else []
    city_line = ", ".join(x for x in (city, tail) if x)
    if city_line:
        lines.append(city_line)
    return lines or None


def _today() -> _dt.date:
    return _dt.date.today()


def _combined(name: str, rec: dict[str, Any]) -> Optional[dict[str, Any]]:
    """A combined field's value: {"parts": [...], "tone": …}, or None when empty.

    A part is a string, {"date": "YYYY-MM-DD"} or {"since": "YYYY-MM-DD"}
    (the date and how long ago, in years and months)."""
    g = rec.get
    if name == "mentorPauseStartDate":
        start, end = _day(g("mentorPauseStartDate")), _day(g("mentorPauseEndDate"))
        if not start and not end:
            return None
        if not start:
            return {"parts": ["Until ", {"date": end}]}
        return {"parts": [{"date": start}, *([" – ", {"date": end}] if end else [" onwards"])]}
    if name == "lastClientAssignedDate":
        d = _day(g("lastClientAssignedDate"))
        return {"parts": [{"since": d}]} if d else None
    if name == "totalLifetimeSessions":
        life, last30, hours = g("totalLifetimeSessions"), g("totalSessionsLast30Days"), g("totalMentoringHours")
        if not life and not last30 and not hours:
            return None
        bits = [f"{int(life or 0)} session" + ("" if int(life or 0) == 1 else "s")]
        if last30:
            bits.append(f"{int(last30)} in the last 30 days")
        if hours:
            h = float(hours)
            bits.append((f"{h:g}") + (" hour" if h == 1 else " hours"))
        return {"parts": [", ".join(bits)]}
    if name == "mentorStartDate":
        d = _day(g("mentorStartDate"))
        return {"parts": [{"since": d}]} if d else None
    if name == "ethicsAgreementAccepted" and _member_record(rec):
        # A member's completeness asks for the terms alone (#130, D3); members
        # from before ruling TS3 (#177) never saw the mentor code.
        if g("termsAccepted") is True:
            return {"parts": ["Terms accepted"]}
        return {"parts": ["Terms pending"], "tone": "amber"}
    if name == "ethicsAgreementAccepted":
        pending = [label for attr, label in (("ethicsAgreementAccepted", "Ethics agreement"),
                                             ("termsAccepted", "Terms"),
                                             ("mentorCodeAccepted", "Mentor code"))
                   if attr in rec and g(attr) is not True]
        if not pending:
            parts = ["All accepted"]
            when = _day(g("ethicsAgreementAcceptanceDateTime"))
            if when:
                parts += [" (ethics agreement ", {"date": when}, ")"]
            return {"parts": parts}
        return {"parts": [", ".join(pending) + " pending"], "tone": "amber"}
    if name == "trainingCompleted":
        if g("trainingCompleted"):
            when = _day(g("trainingCompletionDate"))
            return {"parts": ["Completed ✓"] + ([" ", {"date": when}] if when else [])}
        return {"parts": ["Not completed"], "tone": "amber"}
    if name == "duesStatus":
        status = g("duesStatus")
        paid, renew = _day(g("duesPaymentDate")), _day(g("duesRenewalDate"))
        if not status and not paid and not renew:
            return None
        parts = [str(status or "Status not set")]
        if paid:
            # "Paid Jul 15, 2026", never "Paid, paid Jul 15, 2026".
            parts += [" ", {"date": paid}] if status == "Paid" else [", paid ", {"date": paid}]
        if renew:
            parts += [", renews ", {"date": renew}]
        late = bool(renew and renew < _today().isoformat())
        if late:
            parts.append(" (renewal overdue)")
        return {"parts": parts, "tone": "amber" if status == "Unpaid" or late else None}
    if name == "recordStatus":
        c = g("completeness") or {}
        issues = c.get("issues") or []
        if c.get("status") == "Complete" or (not issues and g("recordStatus") == "Complete"):
            return {"parts": ["Complete"]}
        if issues:
            return {"parts": ["Incomplete: " + "; ".join(issues)], "tone": "amber"}
        return {"parts": [str(g("recordStatus"))]} if g("recordStatus") else None
    if name == "backgroundCheckCompleted":
        if not g("backgroundCheckCompleted") and not g("backgroundCheckDate"):
            return None
        when = _day(g("backgroundCheckDate"))
        return {"parts": ["Done"] + ([" ", {"date": when}] if when else [])}
    if name == "departureDate":
        d, why = _day(g("departureDate")), g("departureReason")
        if not d and not why:
            return None
        parts: list[Any] = []
        if d:
            parts += [{"date": d}]
        if why:
            parts.append((", " if d else "") + str(why))
        return {"parts": parts}
    return None


# A Member's record while MEMBER_REGISTRATION is on (#130, MR9): what the
# applicant wrote is the first group, under this title, not in About them.
APPLICANT_GROUP = "About this applicant"
APPLICANT_FIELD = "mentoringWhyInterested"


def _member_record(rec: dict[str, Any]) -> bool:
    from core.config import get_settings
    from core.member_kinds import is_member

    return get_settings().member_registration and is_member(rec)


def _alerts(rec: dict[str, Any]) -> list[dict[str, Any]]:
    """Anything needing attention, shown under the name (UI-6 colours)."""
    out: list[dict[str, Any]] = []
    applied = rec.get("appliedToMentor")
    if applied and _member_record(rec):
        out.append({"parts": ["Applied to mentor on ", {"date": applied["date"]},
                              f", submission {applied['reference']}"], "tone": "navy"})
    c = rec.get("completeness") or {}
    if c.get("status") == "Incomplete" and c.get("issues"):
        out.append({"parts": ["Incomplete: " + "; ".join(c["issues"])], "tone": "amber"})
    if rec.get("duesStatus") == "Unpaid":
        out.append({"parts": ["Dues unpaid"], "tone": "amber"})
    renew = _day(rec.get("duesRenewalDate"))
    if renew and renew < _today().isoformat() and rec.get("duesStatus") != "Waived":
        out.append({"parts": ["Dues renewal overdue since ", {"date": renew}], "tone": "red"})
    start, end = _day(rec.get("mentorPauseStartDate")), _day(rec.get("mentorPauseEndDate"))
    today = _today().isoformat()
    if start and start <= today and (not end or end >= today):
        out.append({"parts": ["Paused" + (" until " if end else "")] + ([{"date": end}] if end else []), "tone": "amber"})
    return out


def _value(f: ViewField, rec: dict[str, Any], fdefs: dict[str, Any]) -> Any:
    n, kind = f.name, f.kind
    if kind == "parts":
        return _combined(n, rec)
    if kind == "address":
        return _address(rec)
    if kind == "clients":
        cc = rec.get("clientCounts") or {}
        if n == ACTIVE_CLIENTS:
            active = cc.get("activeClients")
            return "Not counted" if active is None else str(active)
        cap = cc.get("maxCapacity", rec.get(n))
        return None if cap is None else "No limit" if cap == -1 else str(cap)
    if kind == "user":
        names = rec.get("assignedUsersNames")
        if n == "assignedUser" and isinstance(names, dict) and names:
            return ", ".join(str(v) for v in names.values())
        return rec.get(n + "Name") or None
    if kind == "link":
        rid = rec.get(n + "Id")
        return {"id": rid, "name": rec.get(n + "Name") or "(no name)"} if rid else None
    if kind == "file":
        fid = rec.get(n + "Id")
        return {"id": fid, "name": rec.get(n + "Name") or "Download"} if fid else None
    if kind == "flag":
        return "Yes" if rec.get(n) else None
    if kind == "birthday":
        from directory.viewservice import MONTHS
        v = str(rec.get(n) or "")
        try:
            return f"{MONTHS[int(v[5:7]) - 1]} {int(v[8:10])}"
        except (ValueError, IndexError):
            return None
    if kind == "longtext" and (fdefs.get(n) or {}).get("type") == "wysiwyg":
        return _html_text(rec.get(n)) or None
    if kind == "bool":
        return bool(rec.get(n)) if n in rec else None
    v = rec.get(n)
    return None if _empty(v) else v


def _clients_fact(rec: dict[str, Any]) -> Optional[str]:
    cc = rec.get("clientCounts") or {}
    active, cap = cc.get("activeClients"), cc.get("maxCapacity", rec.get("maximumClientCapacity"))
    if active is None:
        return None
    if cap in (None, -1):
        return f"{active} client" + ("" if active == 1 else "s")
    return f"{active} of {cap} clients"


async def load_view(client: Any, mentor_id: str, rec: dict[str, Any], *,
                    base: str = "/mentoradmin/api") -> dict[str, Any]:
    """Read what the View screen needs beyond ``rec`` (``service.get_mentor``'s
    record) where this CRM has it, then build the payload. Shared by Mentor
    Administration and Client Administration's mentor pop-up; ``base`` is the
    calling application's API, which serves the photo and the résumé.
    Best-effort: a failed extra read still draws the screen."""
    import logging
    from core.espo import EspoError
    log = logging.getLogger(__name__)
    fdefs = await client.metadata("entityDefs.CMentorProfile.fields") or {}
    extras = extra_select(fdefs)
    if extras:
        try:
            more = await client.get("CMentorProfile", mentor_id, select=",".join(extras))
            for k in extras:
                rec.setdefault(k, more.get(k))
        except EspoError as exc:
            log.warning("mentor %s: View screen extras unavailable: %s", mentor_id, exc)
    if rec.get("contactRecordId"):
        cdefs = await client.metadata("entityDefs.Contact.fields") or {}
        wanted = [n for n in CONTACT_EXTRAS if n in cdefs]
        if wanted:
            try:
                c = await client.get("Contact", rec["contactRecordId"], select=",".join(wanted))
                for k in wanted:
                    rec[k] = c.get(k)
            except EspoError as exc:
                log.warning("mentor %s: birthday and spouse unavailable: %s", mentor_id, exc)
    view = build_view(rec, fdefs, mentor_id, base=base)
    if rec.get("contactRecordId"):
        await _contact_details(client, rec["contactRecordId"], view)
    return view


# The header items the linked Contact's lists stand behind (#136, task 8).
_AFTER = {"Email": "emailAddress", "Phone": "phoneNumber", "Postal address": "address"}


async def _contact_details(client: Any, contact_id: str, view: dict[str, Any]) -> None:
    """Where the linked Contact's details are kept as lists
    (``CONTACT_DETAILS`` on and the CRM has Contact Detail), the screen shows
    them for reading (UI-25): in the header, under the personal email, the
    phone and the home address, the contact's other current ones, each
    tagged with its label; a Companies group with the current companies;
    and a History group, before the bookkeeping, with every ended entry.
    Best-effort: a failed read leaves the screen as it was."""
    import logging

    from core import contact_detail_lists as detail_lists
    from core.espo import EspoError

    system = detail_lists.detail_system()
    if not await detail_lists.lists_on(system):
        return
    try:
        lists = await detail_lists.contact_lists(client, system, contact_id)
    except EspoError as exc:
        logging.getLogger(__name__).warning("contact %s: details unavailable for the View screen: %s",
                                            contact_id, exc)
        return
    if not lists.get("available"):
        return
    parts = detail_lists.view_parts(lists)
    header: list[dict[str, Any]] = []
    for item in view["header"]:
        header.append(item)
        for kind, name in _AFTER.items():
            if item["name"] == name:
                for other in parts["others"].get(kind, []):
                    label = other["label"]
                    # The tag is the entry's own label ("Home", "Sends from").
                    tag = label.rsplit(" ", 1)[0] if not label.startswith("Other ") else "Other"
                    header.append({**other, "col": item.get("col", 1), "tag": tag})
    view["header"] = header
    # Before Mentor Settings, which stands directly above Record (#173).
    at = next((n for n, g in enumerate(view["groups"]) if g.get("muted") or g["title"] == SETTINGS_GROUP),
              len(view["groups"]))
    company = parts["primary"].get("Company")
    companies = ([{"name": "company", "label": "Company", "kind": "link", "always": False, "attention": None,
                   "value": {"id": company["companyId"],
                             "name": (company["companyName"] or "(no name)")
                             + (f", {company['title']}" if company.get("title") else "")},
                   "href": detail_lists.COMPANY_PAGE.replace("{id}", company["companyId"])}] if company else [])
    companies += parts["others"].get("Company", [])
    extra = []
    if companies:
        extra.append({"title": "Companies", "long": False, "muted": False, "items": companies})
    if parts["history"]:
        extra.append({"title": "History", "long": False, "muted": False, "items": parts["history"]})
    view["groups"][at:at] = extra


def build_view(rec: dict[str, Any], fdefs: dict[str, Any], mentor_id: str, *,
               base: str = "/mentoradmin/api") -> dict[str, Any]:
    """The View screen's payload for ``frontend/shared/viewscreen.js``."""
    known = set(fdefs) | set(CONTACT_FIELDS) | {"address", "createdAt", "modifiedAt", "createdBy",
                                                "modifiedBy", "assignedUser", "contactRecord", ACTIVE_CLIENTS}
    groups: list[dict[str, Any]] = []
    header: list[dict[str, Any]] = []
    from core.member_kinds import is_member

    for g in MENTOR_VIEW.groups:
        # A member who does not mentor has no clients to prefer.
        if g.title == PREFERENCES_GROUP and is_member(rec):
            continue
        items = []
        for f in g.fields:
            if f.name not in known:
                continue   # a field this CRM does not have
            v = _value(f, rec, fdefs)
            if v is None and f.mark != ALWAYS:
                continue
            item: dict[str, Any] = {"name": f.name, "label": f.label, "kind": f.kind, "value": v,
                                    "always": f.mark == ALWAYS, "attention": None}
            if f.kind == "parts" and v is not None and v.get("tone"):
                item["tone"] = v["tone"]
            if f.name == "cbmEmail" and v is None and rec.get("mentorStatus") == "Active":
                item["attention"] = "Missing: chapter email"
            if f.kind == "link" and v and f.href:
                item["href"] = f.href.replace("{id}", str(v["id"]))
            if f.kind == "file" and v:
                item["href"] = f"{base}/mentors/{mentor_id}/resume"
            items.append(item)
            if f.name == "ethicsAgreementAccepted" and rec.get("terms"):
                # The day they accepted the terms, while the page at sign-in is
                # on (#177): worked out by core/terms.py, no field of the profile.
                items.append({"name": "termsAcceptedOn", "label": "Terms accepted on", "kind": "parts",
                              "value": {"parts": rec["terms"]["parts"]}, "always": True, "attention": None,
                              **({"tone": rec["terms"]["tone"]} if rec["terms"]["tone"] else {})})
        if g.title == HEADER_GROUP:
            for it in items:
                it["col"], it["tag"] = HEADER_LAYOUT.get(it["name"], (1, None))
            header = items
        elif items:
            groups.append({"title": g.title, "long": g.long, "muted": g.title == "Record", "items": items})
    if _member_record(rec):
        for g in groups:
            own = [it for it in g["items"] if it["name"] == APPLICANT_FIELD]
            if own:
                g["items"] = [it for it in g["items"] if it not in own]
                own[0]["label"] = "Their answers"
                groups = [{"title": APPLICANT_GROUP, "long": True, "muted": False, "items": own},
                          *(x for x in groups if x["items"])]
                break
    facts = []
    if rec.get("mentorType"):
        facts.append({"name": "mentorType", "label": "Type", "value": rec["mentorType"]})
    cf = _clients_fact(rec)
    if cf:
        facts.append({"name": "clients", "label": "Clients", "value": cf})
    if "acceptingNewClients" in rec:
        facts.append({"name": "acceptingNewClients", "label": "Accepting new clients",
                      "value": "Accepting new clients" if rec.get("acceptingNewClients") else "Not accepting new clients"})
    return {
        "id": mentor_id,
        "entity": "CMentorProfile",
        "name": rec.get("name") or "",
        "photo": f"{base}/mentors/{mentor_id}/photo" if rec.get("profilePhotoId") else None,
        "status": {"name": "mentorStatus", "label": "Status", "value": rec["mentorStatus"]} if rec.get("mentorStatus") else None,
        "facts": facts,
        "alerts": _alerts(rec),
        "header": header,
        "groups": groups,
        "compact": True,
        "headerTitles": {"3": "Personal interests"},
        "editable": True,
    }
