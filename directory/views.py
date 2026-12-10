"""Designed View screens (UI-STANDARDS.md UI-25; the pilot of
prds/ui-standards-build-plan.md phase 5, behind UI_PILOT).

A View screen is designed, never generated from a list of fields. Each record
type's arrangement is declared here: the header's key facts, the groups in
reading order, and every field marked ALWAYS (shown even when empty, so a
member sees what has not been entered) or FILLED (shown only when it has a
value). A field of the CRM entity that is neither shown nor deliberately left
out is reported by ``scripts/check_view_fields.py``.

The Company (Account) arrangement is Claude's draft for Doug's final review
(prds/ui-standards-build-choices.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

ALWAYS = "always"   # shown even when empty, as "Not set"
FILLED = "filled"   # shown only when it has a value

# How a value is drawn. "text" is the default.
KINDS = ("text", "url", "phone", "email", "enum", "multi", "address", "longtext",
         "date", "datetime", "bool", "user", "count")


@dataclass(frozen=True)
class ViewField:
    name: str                 # the CRM attribute (an address uses its prefix, e.g. "billingAddress")
    label: str
    mark: str = FILLED        # ALWAYS or FILLED
    kind: str = "text"
    attention: Optional[str] = None   # words shown in amber when an ALWAYS field is empty


@dataclass(frozen=True)
class ViewGroup:
    title: str
    fields: tuple[ViewField, ...]
    long: bool = False        # a full-width section for long text


@dataclass(frozen=True)
class ViewArrangement:
    entity: str
    status_field: Optional[str]          # drawn as the header's status chip
    facts: tuple[str, ...]               # field names shown in the header
    groups: tuple[ViewGroup, ...]
    # Fields of the entity deliberately left off the View screen, with why.
    left_out: tuple[tuple[str, str], ...] = field(default_factory=tuple)

    def fields(self) -> list[ViewField]:
        return [f for g in self.groups for f in g.fields]

    def names(self) -> set[str]:
        return {f.name for f in self.fields()}


# The bookkeeping group, last and muted, on every View screen (UI-25).
BOOKKEEPING = ViewGroup("Record", (
    ViewField("createdAt", "Created", ALWAYS, "datetime"),
    ViewField("createdBy", "Created by", ALWAYS, "user"),
    ViewField("modifiedAt", "Last changed", ALWAYS, "datetime"),
    ViewField("modifiedBy", "Changed by", ALWAYS, "user"),
))

COMPANY_VIEW = ViewArrangement(
    entity="Account",
    status_field="cClientStatus",
    facts=("cCompanyType", "cIndustrySector", "cBusinessStage"),
    groups=(
        ViewGroup("How to reach them", (
            ViewField("phoneNumber", "Phone", ALWAYS, "phone", attention="Missing: phone number"),
            ViewField("emailAddress", "Email", FILLED, "email"),
            ViewField("website", "Website", ALWAYS, "url"),
            ViewField("billingAddress", "Address", ALWAYS, "address"),
        )),
        ViewGroup("The company", (
            ViewField("cCompanyType", "Company type", ALWAYS, "multi", attention="Missing: company type"),
            ViewField("cClientStatus", "Client status", FILLED, "enum"),
            ViewField("cIndustrySector", "Industry sector", ALWAYS, "enum"),
            ViewField("cBusinessStage", "Business stage", FILLED, "enum"),
            ViewField("industry", "Industry", FILLED, "enum"),
            ViewField("assignedUser", "Managed by", FILLED, "user"),
        )),
        ViewGroup("About the company", (
            ViewField("description", "Notes", FILLED, "longtext"),
        ), long=True),
        BOOKKEEPING,
    ),
    left_out=(
        ("name", "the header's title"),
        ("shippingAddress", "the company's mailing address is the billing address"),
        ("type", "replaced by Company type (cCompanyType)"),
        ("sicCode", "not used by the chapter"),
        ("teams", "access, not information for the reader"),
        ("assignedUsers", "access, not information for the reader"),
    ),
)

VIEWS: dict[str, ViewArrangement] = {"companies": COMPANY_VIEW}
