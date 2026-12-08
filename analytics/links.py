"""Where a row in an Analytics table links to: always a page in the
applications, never the CRM.

Users never sign in to the CRM (Doug, 12-08-26, ``OPEN-ITEMS.md`` #110 (9),
option A): a record type with a page of its own links to it; a record type
shown only inside another record links to that record's page, when the row
carries the parent's id; any other record type is plain text.

Every record type a table can name must appear in exactly one of ``PAGES``,
``PARENTS`` or ``NO_PAGE``; a test fails otherwise
(``tests/test_analytics_links.py``).
"""
from __future__ import annotations

from typing import Any, Optional

# A record type with a page of its own in the applications.
PAGES: dict[str, str] = {
    "CEngagement": "/assignments/?engagement={id}",
    "CPartnerProfile": "/partnersessions/record/{id}",
    "CSponsorProfile": "/sponsorsessions/record/{id}",
    "Account": "/directory/companies/record/{id}",
    "Contact": "/directory/contacts/record/{id}",
    "CMentorProfile": "/directory/mentors/record/{id}",
    "CEvent": "/events/?event={id}",
}

# A record type shown inside another record: (the row's field holding the
# parent's id, the parent's record type), tried in order.
PARENTS: dict[str, tuple[tuple[str, str], ...]] = {
    "CSession": (("engagementId", "CEngagement"),
                 ("partnerSessionId", "CPartnerProfile"),
                 ("sponsorProfileId", "CSponsorProfile")),
    "CContribution": (("sponsorProfileId", "CSponsorProfile"),),
    "CSurveyResponse": (("eventId", "CEvent"), ("engagementId", "CEngagement")),
}

# A record type with no page and no parent page: its rows are plain text.
NO_PAGE: frozenset[str] = frozenset({
    "CClientProfile", "CInformationRequest", "COutreachCampaign",
})


def parent_fields(entity: str) -> list[str]:
    """The fields a table of ``entity`` must read for its links."""
    return [f for f, _ in PARENTS.get(entity, ())]


def target(entity: str, record_id: Any, row: dict[str, Any]) -> Optional[tuple[str, str]]:
    """``(record type, id)`` of the page a row opens, or None."""
    if not entity or not record_id:
        return None
    if entity in PAGES:
        return entity, str(record_id)
    for field, parent in PARENTS.get(entity, ()):
        if row.get(field):
            return parent, str(row[field])
    return None


def href(entity: str, record_id: Any, row: dict[str, Any]) -> Optional[str]:
    """The application address a row opens, or None for plain text."""
    t = target(entity, record_id, row)
    return PAGES[t[0]].format(id=t[1]) if t else None


def add_links(rows_: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Give each row that names a record its application link. A row that
    already carries ``href`` keeps it. ``pageEntity`` and ``pageId`` name the
    record the link opens, so a page that shows engagements in another
    application (Client Management) can point the link there instead."""
    for r in rows_:
        if r.get("href"):
            continue
        t = target(r.get("entity") or "", r.get("recordId"), r)
        if t:
            r["pageEntity"], r["pageId"] = t
            r["href"] = PAGES[t[0]].format(id=t[1])
    return rows_
