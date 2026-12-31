"""Campaign audiences — named lists and the engine that runs them (build plan
§ 7c, reshaped by § 7e.8; rulings 58–68 and 90–94). Leads, contacts, clients
(an engagement), partners and funders; fields reached through a link; lists of
lists; imports.

A **dynamic** list is a search and nothing else (rulings 90–92): its recipe is
``{"include": [group, …], "exclude": [group, …]}``, and its members are the
union of the Include groups minus the union of the Leave out groups. Leave out
always wins; groups have no order. A group is one of:

- ``match``  — every record of one type matching all its conditions (ruling 63);
- ``list``   — everyone on another list (a static exclusion list, typically);
- ``import`` — the records a pasted file names (CRM ids, or email addresses
               for leads and contacts); a row matching nothing is counted,
               never created.

It runs again at every campaign build. A person kept off it goes onto a static
exclusion list the dynamic list leaves out (the member grid's *Exclude*).

A **static** list is people added by hand and nothing else (rulings 91, 94):
its recipe is empty and never run. Its *Add people* uses the same condition
panel, copied once, no search saved. A list's kind is fixed (ruling 93).

The fields a group may use are a curated list per type (ruling 63) — the
setting ``CAMPAIGN_LIST_FIELDS``, editable at /setup, the defaults below when
empty. A name with dots follows links: ``engagementClient.industrySector`` is
the client profile's sector; ``engagementClient.linkedCompany.billingAddressPostalCode``
goes on to its Company. Every run is under the organisation-wide API key, like
every campaign selection; a marketing user sees a record's name and the curated
fields only.

**Two engines, one switch** (#141, ``prds/141-list-contact-fields-plan.md``
§ 8). Where ``direct_reads`` holds (the switch "Campaign list query", the
newer list screens and the CRM database connection), ``catalogue`` answers a
``DirectCatalogue``: a "Records matching conditions" group may use any field
``campaigns/list_fields.py`` offers, its conditions may nest as "all of" and
"any of" (``tree``, ruling LF9), and it runs as one query on the CRM's own
database (``campaigns/audience_sql.py``). When that database does not answer,
the list is not run and says so (``ListUnavailable``): it never falls back
to the other engine. Everywhere else every list runs as before, and a nested
group is refused in words, never run wrongly. Every other kind of group, and
everything after the members are known (rulings 59, 60, 62), is the same in
both.

**Members are records; recipients are resolved at build time, per channel**
(§ 7c.2) and the send-time checks always apply (ruling 62): consent (rulings 9
and 19), a lead's exit or Disqualified status, a dead address (ruling 15),
one card per business for a lead (ruling 14 as scoped by ruling 68). A client,
partner or funder reaches its primary contact, or every contact on the record
when the campaign ticks *Include every contact* (ruling 59). A Mentor, Member
or Administrator contact is emailed at their ``cbmEmail`` only (ruling 60).
"""

from __future__ import annotations

import html
import logging
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Optional

from core.config import Settings
from core import contact_details, long_lists
from core.crm_upsert import CONTACT_TYPE_FIELD
from core.espo import EspoError
from core.member_kinds import MEMBER_CONTACT_TYPES
from core.phone import e164_or_none
from core.postal import Address

from . import config as cfg
from .audience_store import KIND_STATIC, STATE_IN

log = logging.getLogger("cbm_intake.campaigns.audience")

_PAGE = 200
_ID_BATCH = 100
#: A group whose result exceeds this is refused — "narrow it" (§ 7c.4).
STEP_CAP = 20000
#: A condition reached through a link resolves to the linked records' ids
#: first; above this many the group is refused. Fewer are still too many for
#: one web address, so every read below asks in parts (``core.long_lists``).
VIA_CAP = 2000
#: Rows a pasted import may hold.
IMPORT_CAP = 2000
#: How deep "members of another list" may nest.
LIST_DEPTH = 5

GROUP_MATCH = "match"
GROUP_LIST = "list"
GROUP_IMPORT = "import"
#: A recipe the conditions cannot express, written in code (build plan § 7e.9,
#: M8): only a ready-made list carries one, and a list saved through the API
#: may not (``campaigns/ready_made.py``).
GROUP_BUILTIN = "builtin"
#: Partner and funder associations (prds/partner-association-plan.md): the
#: companies and people associated with chosen partners or funders, and the
#: people who attended (or registered for) chosen events.
GROUP_ASSOCIATED = "associated"
GROUP_ATTENDED = "attended"
GROUP_KINDS = (GROUP_MATCH, GROUP_LIST, GROUP_IMPORT, GROUP_BUILTIN, GROUP_ASSOCIATED, GROUP_ATTENDED)
GROUP_LABELS = {GROUP_MATCH: "Records matching conditions", GROUP_LIST: "Everyone on another list",
                GROUP_IMPORT: "The records a file names", GROUP_BUILTIN: "A ready-made selection",
                GROUP_ASSOCIATED: "Associated with a partner or funder",
                GROUP_ATTENDED: "Attended an event"}
#: The association reasons, in the words a group shows.
ASSOC_REASON_WORDS = {"Referred to CBM": "referred to us", "Attended an event": "attended their event",
                      "Referred by CBM": "referred to them by a mentor"}
#: The built-in selections, each by its key: what it selects, in words.
BUILTIN_DORMANT = "dormant_clients"
BUILTINS = {BUILTIN_DORMANT: "Clients whose engagements are all closed, the latest more than {days} days ago"}
SIDES = ("include", "exclude")
SIDE_LABELS = {"include": "Include", "exclude": "Leave out"}

TYPES: dict[str, dict[str, str]] = {
    "lead": {"entity": cfg.PROSPECT, "label": "Leads", "one": "Lead"},
    "contact": {"entity": cfg.CONTACT, "label": "Contacts", "one": "Contact"},
    "client": {"entity": "CEngagement", "label": "Clients", "one": "Client"},
    "partner": {"entity": "CPartnerProfile", "label": "Partners", "one": "Partner"},
    "funder": {"entity": "CSponsorProfile", "label": "Funders", "one": "Funder"},
}
TYPES_BUILT = ("lead", "contact", "client", "partner", "funder")
#: The record types whose people are reached through the record (ruling 59).
ORG_TYPES = ("client", "partner", "funder")

#: § 7c.3, verified against crm-test's metadata on 10-20-26. ``industry`` on a
#: lead (ruling 66) and ``funderStatus`` (ruling 67) are offered only where the
#: CRM has them; so are the lead's ``qualificationLevel`` and ``phone`` (added
#: by M7, owed from M6's live pass: the ready-made lists of M8 filter on the
#: level).
DEFAULT_FIELDS: dict[str, list[str]] = {
    "lead": ["leadStatus", "leadSource", "industry", "mailingAddressPostalCode", "mailingAddressCity",
             "importBatch", "createdAt", "qualifiedAt", "sideExit", "qualificationLevel", "phone"],
    "contact": [CONTACT_TYPE_FIELD, "cFunnelStage", "cMarketingOptIn", "cSmsOptIn", "cHowDidYouHear",
                "addressPostalCode", "createdAt"],
    "client": ["engagementStatus", "closeDate", "closeReason", "engagementStartDate", "mentoringFocusAreas",
               "referringPartner", "outreachCampaign", "engagementClient.industrySector",
               "engagementClient.annualRevenueRange", "engagementClient.numberOfEmployees",
               "engagementClient.isHomeBased", "engagementClient.linkedCompany.billingAddressPostalCode"],
    "partner": ["partnershipStatus", "partnershipType", "partnerManager", "partnershipStartDate", "lastContacted",
                "partnerCompany.cIndustrySector", "partnerCompany.billingAddressPostalCode"],
    "funder": ["funderStatus", "cBMSponsorManager", "lastContribution", "totalContribution", "lastContacted",
               "sponsorCompany.cSponsorshipLevel", "sponsorCompany.cSponsorshipRenewalDate",
               "sponsorCompany.billingAddressPostalCode"],
}
DEFAULT_LABELS: dict[str, dict[str, str]] = {
    "lead": {"leadStatus": "Lead status", "leadSource": "Lead Source", "industry": "Industry",
             "qualificationLevel": "Level", "phone": "Phone",
             "mailingAddressPostalCode": "Postal code", "mailingAddressCity": "City",
             "importBatch": "Import batch", "createdAt": "Arrived", "qualifiedAt": "Qualified on",
             "sideExit": "Exit"},
    "contact": {CONTACT_TYPE_FIELD: "Contact type", "cFunnelStage": "Funnel stage",
                "cMarketingOptIn": "Marketing opt-in", "cSmsOptIn": "Text-message opt-in",
                "cHowDidYouHear": "How did you hear", "addressPostalCode": "Postal code",
                "createdAt": "Created"},
    "client": {"engagementStatus": "Engagement status", "closeDate": "Close date", "closeReason": "Close reason",
               "engagementStartDate": "Start date", "mentoringFocusAreas": "Mentoring focus areas",
               "referringPartner": "Referring partner", "outreachCampaign": "Outreach campaign",
               "engagementClient.industrySector": "Industry sector",
               "engagementClient.annualRevenueRange": "Annual revenue range",
               "engagementClient.numberOfEmployees": "Number of employees",
               "engagementClient.isHomeBased": "Home-based",
               "engagementClient.linkedCompany.billingAddressPostalCode": "Company postal code"},
    "partner": {"partnershipStatus": "Partnership status", "partnershipType": "Partnership type",
                "partnerManager": "Partner manager", "partnershipStartDate": "Partnership start date",
                "lastContacted": "Last contacted", "partnerCompany.cIndustrySector": "Industry sector",
                "partnerCompany.billingAddressPostalCode": "Company postal code"},
    "funder": {"funderStatus": "Funder status", "cBMSponsorManager": "Funder manager",
               "lastContribution": "Last contribution", "totalContribution": "Total contribution",
               "lastContacted": "Last contacted", "sponsorCompany.cSponsorshipLevel": "Sponsorship level",
               "sponsorCompany.cSponsorshipRenewalDate": "Sponsorship renewal date",
               "sponsorCompany.billingAddressPostalCode": "Company postal code"},
}
#: The record's display name, per type.
NAME_FIELDS = {"lead": "name,businessName", "contact": "name", "client": "name", "partner": "name", "funder": "name"}

#: Contact types that are the chapter's own people: emailed at their cbmEmail
#: only (ruling 60, the standing cbm-members rule).
MEMBER_TYPES = MEMBER_CONTACT_TYPES
#: The "No type" choice for the contact-type picker (ruling 60).
NO_TYPE = "__none__"

# --- operators, by the field's family -----------------------------------------------------

FAMILY_OF_TYPE = {
    "enum": "choice", "multiEnum": "multi", "array": "multi", "checklist": "multi",
    "varchar": "text", "text": "text", "email": "text", "phone": "text", "url": "text",
    "date": "date", "datetime": "date", "datetimeOptional": "date",
    "int": "number", "float": "number", "currency": "number",
    "bool": "bool", "link": "link",
}
OPERATORS: dict[str, list[tuple[str, str]]] = {
    "choice": [("in", "is one of"), ("notIn", "is not one of"), ("isEmpty", "is empty"), ("isNotEmpty", "is not empty")],
    "multi": [("anyOf", "includes any of"), ("noneOf", "includes none of"), ("isEmpty", "is empty"), ("isNotEmpty", "is not empty")],
    "text": [("in", "is one of (separate with commas)"), ("contains", "contains"), ("startsWith", "starts with"), ("equals", "is exactly"), ("isEmpty", "is empty"), ("isNotEmpty", "is not empty")],
    "date": [("after", "after"), ("before", "before"), ("lastDays", "within the last N days"),
             ("olderDays", "more than N days ago"), ("isEmpty", "is empty"), ("isNotEmpty", "is not empty")],
    "number": [("atLeast", "at least"), ("atMost", "at most"), ("isEmpty", "is empty"), ("isNotEmpty", "is not empty")],
    "bool": [("isTrue", "is ticked"), ("isFalse", "is not ticked")],
    "link": [("in", "is one of"), ("notIn", "is not one of"), ("isEmpty", "is empty"), ("isNotEmpty", "is not empty")],
}


class AudienceError(Exception):
    """A list or group a marketing user can fix — the message says how."""


class ListUnavailable(AudienceError):
    """The list reads the CRM's database (#141), and the database did not
    answer. The list is not run; nothing falls back to the other engine."""


#: The words when the CRM's database does not answer (#141 § 8).
UNAVAILABLE = ("The list was not run: it is read from the CRM's database, which did not answer. {reason} "
               "Nothing was changed. Try again in a few minutes; if it goes on, a CRM administrator checks "
               "the CRM database settings at System Settings.")
#: The same, for the members page, a list's filters and its export (task 5).
MEMBERS_UNAVAILABLE = ("The members could not be read: they come from the CRM's database, which did not answer. "
                       "{reason} Try again in a few minutes; if it goes on, a CRM administrator checks the CRM "
                       "database settings at System Settings.")
#: The words for a nested group where the database is not read (#141 § 8).
NESTED_OFF = ("its conditions are gathered into “all of” and “any of” sets, which run only where Campaign "
              "list query is switched on at System Settings and the CRM database connection is set up "
              "there — switch it on, or make the group one plain set of conditions.")


def direct_reads(settings: Any) -> bool:
    """Do lists run through the CRM's database here (#141 § 8)? Only where the
    switch "Campaign list query" is on, the newer list screens are on and every
    setting of the CRM database connection is present. Read per request."""
    if settings is None or not getattr(settings, "campaign_list_query", False):
        return False
    if not getattr(settings, "campaign_list_screens", False):
        return False
    from core import crm_db

    return crm_db.configured(settings)


def is_direct(cat: Any) -> bool:
    """Was this catalogue made for the database engine?"""
    return bool(getattr(cat, "direct", False))


class DirectCatalogue(dict):
    """Today's catalogue (type -> its curated fields, for the page) carrying
    the database engine: ``fields_catalogue`` resolves any offered field, and
    ``ready`` adds each field a recipe names before it is checked, described
    or run. Made by ``catalogue`` where ``direct_reads`` holds."""

    direct = True

    def __init__(self, base: dict[str, Any], fields_catalogue: Any, settings: Any, client: Any):
        super().__init__(base)
        self.fields_catalogue = fields_catalogue
        self.settings = settings
        self.client = client


# --- the curated field list (ruling 63) -----------------------------------------------------

def parse_field_setting(text: str) -> dict[str, list[str]]:
    """``lead: leadStatus, leadSource; contact: cContactType`` → per-type lists.
    Empty or unparseable ⇒ {} (the defaults apply)."""
    out: dict[str, list[str]] = {}
    for part in re.split(r"[;\n]+", text or ""):
        if ":" not in part:
            continue
        kind, fields = part.split(":", 1)
        kind = kind.strip().lower()
        names = [f.strip() for f in fields.split(",") if f.strip()]
        if kind and names:
            out[kind] = names
    return out


def configured_fields(settings: Optional[Settings]) -> dict[str, list[str]]:
    custom = parse_field_setting(getattr(settings, "campaign_list_fields", "") or "")
    return {t: list(custom.get(t) or DEFAULT_FIELDS.get(t, [])) for t in TYPES}


async def _meta(client, key: str) -> dict[str, Any]:
    try:
        defs = await client.metadata(key)
    except Exception:  # noqa: BLE001
        return {}
    return defs if isinstance(defs, dict) else {}


_ESCAPED = re.compile(r"&(?:amp|lt|gt|quot|#0?39);")


def label_text(label: Any) -> str:
    """One of the CRM's own words as plain text. The CRM keeps a label typed
    in Entity Manager escaped for HTML (``People&#039;s company entries``) and
    answers it so. It is read back once, here, where labels enter the lists;
    the pages escape every label themselves when they draw it."""
    return _ESCAPED.sub(lambda m: html.unescape(m.group()), str(label))


async def _labels(client, entity: str) -> dict[str, str]:
    i18n = getattr(client, "i18n", None)
    if not i18n:
        return {}
    try:
        data = await i18n(entity) or {}
    except Exception:  # noqa: BLE001
        return {}
    fields = data.get("fields") if isinstance(data, dict) else None
    return {k: label_text(v) for k, v in fields.items() if v} if isinstance(fields, dict) else {}


def _humanize(name: str) -> str:
    n = re.sub(r"^c(?=[A-Z])", "", name.split(".")[-1])
    n = re.sub(r"([a-z])([A-Z])", r"\1 \2", n)
    return n[:1].upper() + n[1:].lower()


async def resolve_path(client, entity: str, name: str) -> Optional[dict[str, Any]]:
    """A field name, possibly through links (``a.b.field``), as the hops to
    walk and the leaf field's definition — or None when the CRM lacks any part.
    A hop is a belongsTo (the key is on this side, ``<link>Id``) or a hasOne
    (the key is on the other side, the foreign link's ``<foreign>Id``)."""
    parts = name.split(".")
    hops = []
    current = entity
    for link in parts[:-1]:
        links = await _meta(client, f"entityDefs.{current}.links")
        ld = links.get(link)
        if not isinstance(ld, dict) or not ld.get("entity"):
            return None
        if ld.get("type") == "belongsTo":
            hops.append({"link": link, "from": current, "to": ld["entity"], "kind": "belongsTo"})
        elif ld.get("type") == "hasOne" and ld.get("foreign"):
            hops.append({"link": link, "from": current, "to": ld["entity"], "kind": "hasOne",
                         "foreign": ld["foreign"]})
        else:
            return None
        current = ld["entity"]
    defs = await _meta(client, f"entityDefs.{current}.fields")
    leaf = defs.get(parts[-1])
    if not isinstance(leaf, dict) or leaf.get("disabled"):
        return None
    out: dict[str, Any] = {"hops": hops, "entity": current, "leaf": parts[-1], "def": leaf}
    if leaf.get("type") == "link":
        links = await _meta(client, f"entityDefs.{current}.links")
        target = (links.get(parts[-1]) or {}).get("entity")
        if not target or (links.get(parts[-1]) or {}).get("type") != "belongsTo":
            return None
        out["target"] = target
    return out


async def _link_options(client, entity: str) -> list[dict[str, str]]:
    try:
        page = await client.list(entity, select="id,name", max_size=_PAGE, order_by="name", order="asc")
    except EspoError as exc:
        log.warning("audience: %s options unreadable: %s", entity, exc)
        return []
    return [{"value": r["id"], "label": r.get("name") or r["id"]} for r in page.get("list", []) if r.get("id")]


async def catalogue(client, settings: Optional[Settings], *, types: Iterable[str] = TYPES_BUILT,
                    direct: Optional[bool] = None, choices: bool = True) -> dict[str, Any]:
    """The catalogue every check, sentence and run of a list goes through.

    Where ``direct_reads`` holds (or ``direct`` says so), a ``DirectCatalogue``:
    the curated fields for the page as today, less any the database engine
    does not offer (a withheld field, LF7), and any other offered field once
    ``ready`` has seen a recipe name it. Otherwise today's catalogue.
    ``direct=False`` asks for today's catalogue whatever the switch says.
    ``choices=False`` (database engine only) leaves out the records a link
    condition may name, for a caller that only words a saved recipe:
    ``ready`` reads the names that recipe holds."""
    types = list(types)
    if not (direct_reads(settings) if direct is None else direct):
        return await _curated_catalogue(client, settings, types=types)
    from . import list_fields

    fields_cat = list_fields.Catalogue(client, settings)
    # The same short list, made from the descriptions the database engine
    # reads together and keeps, in place of asking the CRM one by one again.
    base = await _curated_catalogue(await fields_cat.described(), settings, types=types, choices=choices)
    for t in types:
        kept = []
        for entry in base[t]["fields"]:
            try:
                await fields_cat.resolve(t, entry["field"])
            except AudienceError:
                base[t]["missing"].append(entry["field"])
                continue
            kept.append(entry)
        base[t]["fields"] = kept
    return DirectCatalogue(base, fields_cat, settings, client)


async def _link_names(client, entity: str, ids: list[str]) -> list[dict[str, str]]:
    """The names of chosen records of a link, for the sentence; best-effort."""
    out: list[dict[str, str]] = []
    for i in range(0, len(ids), _ID_BATCH):
        try:
            page = await client.list(entity, select="id,name", max_size=_PAGE,
                                     where=[{"type": "in", "attribute": "id", "value": ids[i:i + _ID_BATCH]}])
        except Exception as exc:  # noqa: BLE001 — a sentence without names is still a sentence
            log.info("audience: names of %s unreadable: %s", entity, exc)
            return out
        out += [{"value": r["id"], "label": r.get("name") or r["id"]} for r in page.get("list", []) if r.get("id")]
    return out


async def ready_group(cat: Any, group: dict[str, Any]) -> None:
    """Database engine only: add to ``cat`` every field a match group names
    that the database engine offers, so that ``check_recipe``,
    ``describe_group`` and the members page read it as a curated one. A field
    it does not offer stays out, and the check says "no longer offered"."""
    if not is_direct(cat) or group.get("kind", GROUP_MATCH) != GROUP_MATCH:
        return
    kind = group.get("type") or ""
    if kind not in cat:
        return
    entries = {f["field"]: f for f in cat[kind]["fields"]}
    for cond in group_conditions(group):
        name = cond["field"]
        entry = entries.get(name)
        if entry is None:
            try:
                found = await cat.fields_catalogue.resolve(kind, name)
            except AudienceError:
                continue
            entry = found.entry()
            entry["target"] = found.field.target
            entries[name] = entry
            cat[kind]["fields"].append(entry)
        if entry.get("family") == "link" and entry.get("target"):
            named = {o["value"] for o in entry.get("options") or [] if isinstance(o, dict)}
            wanted = [v for v in _as_list(cond.get("value")) if v not in named]
            if wanted:
                entry["options"] = list(entry.get("options") or []) + await _link_names(
                    cat.client, entry["target"], wanted)


async def ready(cat: Any, recipe: dict[str, Any]) -> None:
    """``ready_group`` for every group of a recipe. Today's catalogue: nothing."""
    if not is_direct(cat):
        return
    for _side, _i, g in groups(recipe):
        await ready_group(cat, g)


async def _curated_catalogue(client, settings: Optional[Settings], *,
                             types: Iterable[str] = TYPES_BUILT, choices: bool = True) -> dict[str, Any]:
    """The fields a group may use, per type, read live: label, family, operators
    and the CRM's options. A configured field the CRM lacks is listed under
    ``missing`` rather than offered (ruling 63: flagged, never silently used)."""
    wanted = configured_fields(settings)
    out: dict[str, Any] = {}
    for t in types:
        entity = TYPES[t]["entity"]
        labels = await _labels(client, entity)
        fields, missing = [], []
        for name in wanted.get(t, []):
            path = await resolve_path(client, entity, name)
            if not path:
                missing.append(name)
                continue
            d = path["def"]
            family = FAMILY_OF_TYPE.get(d.get("type") or "varchar", "")
            if not family:
                missing.append(name)
                continue
            label = DEFAULT_LABELS.get(t, {}).get(name) or (labels.get(name) if not path["hops"] else None) \
                or _humanize(name)
            if path["hops"] and name not in DEFAULT_LABELS.get(t, {}):
                label += " (" + " → ".join(_humanize(h["link"]).lower() for h in path["hops"]) + ")"
            entry: dict[str, Any] = {
                "field": name, "label": label, "family": family,
                "operators": [{"op": o, "label": lab} for o, lab in OPERATORS[family]],
                "hops": path["hops"], "leaf": path["leaf"], "leafEntity": path["entity"],
            }
            if family in ("choice", "multi"):
                entry["options"] = [o for o in (d.get("options") or []) if o not in (None, "")]
                if family == "multi" and name == CONTACT_TYPE_FIELD:
                    entry["options"].append(NO_TYPE)
                    entry["noTypeLabel"] = "No type"
            if family == "link":
                if choices:
                    entry["options"] = await _link_options(client, path["target"])
                else:
                    entry.update(options=[], target=path["target"])
            fields.append(entry)
        out[t] = {"label": TYPES[t]["label"], "entity": entity, "fields": fields, "missing": missing}
    return out


def field_map(cat: dict[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
    return {t: {f["field"]: f for f in v["fields"]} for t, v in cat.items()}


# --- recipes: Include and Leave out (ruling 90) ------------------------------------------------

def _import_values(v: Any) -> list[str]:
    if isinstance(v, str):
        v = re.split(r"[\s,;]+", v)
    return [str(x).strip().strip('"') for x in (v or []) if str(x).strip().strip('"')]


def empty_recipe() -> dict[str, Any]:
    return {"include": [], "exclude": []}


def normalise_group(g: Any) -> Optional[dict[str, Any]]:
    """One group's shape; the catalogue check is ``check_recipe``."""
    if not isinstance(g, dict):
        return None
    kind = str(g.get("kind") or "")
    if kind == GROUP_LIST:
        return {"kind": GROUP_LIST, "listId": str(g.get("listId") or "")}
    if kind == GROUP_IMPORT:
        return {"kind": GROUP_IMPORT, "type": str(g.get("type") or ""), "values": _import_values(g.get("values"))}
    if kind == GROUP_ASSOCIATED:
        ids = lambda v: [str(x) for x in (v or []) if x]  # noqa: E731
        names = lambda v: {str(k): str(n) for k, n in (v or {}).items()} if isinstance(v, dict) else {}  # noqa: E731
        return {"kind": GROUP_ASSOCIATED, "partners": ids(g.get("partners")), "funders": ids(g.get("funders")),
                "reasons": [r for r in ids(g.get("reasons")) if r in ASSOC_REASON_WORDS],
                "every": bool(g.get("every")), "names": names(g.get("names"))}
    if kind == GROUP_ATTENDED:
        return {"kind": GROUP_ATTENDED, "events": [str(x) for x in (g.get("events") or []) if x],
                "status": "registered" if g.get("status") == "registered" else "attended",
                "every": bool(g.get("every")),
                "names": {str(k): str(n) for k, n in (g.get("names") or {}).items()} if isinstance(g.get("names"), dict) else {}}
    if kind == GROUP_BUILTIN:
        days = _number(g.get("days"))
        return {"kind": GROUP_BUILTIN, "type": "contact", "builtin": str(g.get("builtin") or ""),
                "days": int(days) if days is not None and days >= 0 else 365}
    conds = [{"field": str(c["field"]), "op": str(c["op"]), "value": c.get("value")}
             for c in g.get("conditions") or [] if isinstance(c, dict) and c.get("field") and c.get("op")]
    out: dict[str, Any] = {"kind": kind or GROUP_MATCH, "type": str(g.get("type") or ""), "conditions": conds}
    if (kind or GROUP_MATCH) == GROUP_MATCH and isinstance(g.get("tree"), dict):
        # Nested conditions (#141, ruling LF9). A tree that says no more than
        # "all of these" is kept as today's flat list, so a group saved
        # before the tree, or sent as one by the builder, is stored as before.
        from .audience_sql import conditions_in, normalise_tree

        tree = simplify_tree(normalise_tree(g["tree"]))
        flat = _flat_all(tree)
        if flat is not None:
            out["conditions"] = flat
        else:
            out["conditions"] = list(conditions_in(tree))
            out["tree"] = tree
    return out


def _is_node(item: Any) -> bool:
    return isinstance(item, dict) and ("all" in item or "any" in item)


def simplify_tree(node: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """One way to write each tree: a set inside a set of the same kind is
    merged into it, and a set holding one item is that item. The meaning
    never changes. A tree whose top is a single condition becomes "all of"
    that condition."""
    def walk(item: Any) -> Any:
        if not _is_node(item):
            return item
        join = "all" if "all" in item else "any"
        items: list[Any] = []
        for child in item[join]:
            child = walk(child)
            if _is_node(child) and join in child:
                items.extend(child[join])
            else:
                items.append(child)
        return items[0] if len(items) == 1 else {join: items}

    if not node:
        return None
    made = walk(node)
    return made if _is_node(made) else {"all": [made]}


def _flat_all(tree: Optional[dict[str, Any]]) -> Optional[list[dict[str, Any]]]:
    """The tree as today's flat list of conditions, when it is one "all of"
    holding conditions only (or empty); None when it nests."""
    if not tree:
        return []
    if "all" in tree and not any(_is_node(i) for i in tree["all"]):
        return list(tree["all"])
    return None


def is_nested(group: dict[str, Any]) -> bool:
    """Does a match group gather its conditions into "all of" / "any of"
    sets (#141, LF9)? Such a group runs only through the CRM's database."""
    return group.get("kind", GROUP_MATCH) == GROUP_MATCH and isinstance(group.get("tree"), dict)


def group_tree(group: dict[str, Any]) -> dict[str, Any]:
    """A match group's conditions as a tree: its own, or its flat list as
    one "all of" (a saved group opens as one "all of", LF9)."""
    return group["tree"] if is_nested(group) else {"all": list(group.get("conditions") or [])}


def group_conditions(group: dict[str, Any]) -> list[dict[str, Any]]:
    """Every condition of a match group, however it is nested."""
    if is_nested(group):
        from .audience_sql import conditions_in

        return list(conditions_in(group["tree"]))
    return list(group.get("conditions") or [])


def recipe_is_nested(recipe: dict[str, Any]) -> bool:
    return any(is_nested(g) for _s, _i, g in groups(recipe))


def too_deep_words() -> str:
    from .audience_sql import MAX_DEPTH

    return f"Conditions may be set inside one another at most {MAX_DEPTH} deep — take one level out."


def too_deep(recipe: Any) -> bool:
    """Does a recipe AS SENT hold a tree deeper than the engine takes? The
    shape check would drop the deeper sets, which would change the list's
    meaning without a word, so the save refuses it first."""
    from .audience_sql import MAX_DEPTH

    def depth(item: Any) -> int:
        if not _is_node(item):
            return 0
        children = item.get("all") if isinstance(item.get("all"), list) else item.get("any")
        return 1 + max((depth(c) for c in children or []), default=0)

    recipe = recipe if isinstance(recipe, dict) else {}
    return any(isinstance(g, dict) and depth(g.get("tree")) > MAX_DEPTH
               for side in SIDES for g in recipe.get(side) or [])


def normalise_recipe(recipe: Any) -> dict[str, Any]:
    """Shape only: ``{"include": [group], "exclude": [group]}``."""
    recipe = recipe if isinstance(recipe, dict) else {}
    return {side: [n for n in (normalise_group(g) for g in recipe.get(side) or []) if n] for side in SIDES}


def groups(recipe: dict[str, Any]) -> Iterable[tuple[str, int, dict[str, Any]]]:
    """Every group as (side, 1-based index, group)."""
    for side in SIDES:
        for i, g in enumerate(recipe.get(side) or [], start=1):
            yield side, i, g


def has_builtin(recipe: dict[str, Any]) -> bool:
    return any(g.get("kind") == GROUP_BUILTIN for _s, _i, g in groups(recipe))


def referenced_lists(recipe: dict[str, Any]) -> list[str]:
    return [g["listId"] for _s, _i, g in groups(recipe) if g.get("kind") == GROUP_LIST and g.get("listId")]


def group_label(side: str, i: int) -> str:
    return f"{SIDE_LABELS[side]} group {i}"


def check_recipe(recipe: dict[str, Any], cat: dict[str, Any]) -> list[dict[str, Any]]:
    """Every problem, per group, in words a marketing user can act on. Empty
    means the recipe can run."""
    fmap = field_map(cat)
    problems: list[dict[str, Any]] = []

    def bad(side: str, i: int, msg: str) -> None:
        problems.append({"side": side, "group": i, "message": msg})

    if not recipe.get("include"):
        bad("include", 0, "A dynamic list needs at least one Include group. Edit the list and add one under Include.")
    for side, i, g in groups(recipe):
        at = group_label(side, i)
        if g["kind"] not in GROUP_KINDS:
            bad(side, i, f"{at}: choose what the group holds.")
            continue
        if g["kind"] == GROUP_LIST:
            if not g.get("listId"):
                bad(side, i, f"{at}: choose the list whose members it holds.")
            continue
        if g["kind"] == GROUP_BUILTIN:
            if g.get("builtin") not in BUILTINS:
                bad(side, i, f"{at}: this ready-made selection is no longer offered.")
            continue
        if g["kind"] == GROUP_ASSOCIATED:
            if not (g.get("partners") or g.get("funders")):
                bad(side, i, f"{at}: choose at least one partner or funder.")
            continue
        if g["kind"] == GROUP_ATTENDED:
            if not g.get("events"):
                bad(side, i, f"{at}: choose at least one event.")
            continue
        if g["type"] not in TYPES_BUILT:
            bad(side, i, f"{at}: choose what it selects (leads, contacts, clients, partners or funders).")
            continue
        if g["kind"] == GROUP_IMPORT:
            vals = g.get("values") or []
            if not vals:
                bad(side, i, f"{at}: paste the CRM ids or email addresses, or choose a file.")
            elif len(vals) > IMPORT_CAP:
                bad(side, i, f"{at}: a file may hold at most {IMPORT_CAP:,} rows — split it into two groups.")
            elif g["type"] in ORG_TYPES and any("@" in v for v in vals):
                bad(side, i, f"{at}: {TYPES[g['type']]['label'].lower()} are matched by CRM id only — "
                             "email addresses match leads and contacts.")
            continue
        problems.extend({"side": side, "group": i, "message": f"{at}: {m}"}
                        for m in group_problems(g, cat, fmap))
        # A contacts Include names the contact types it reaches: a chapter
        # member is never swept in by accident.
        if side == "include" and g["type"] == "contact" and not names_contact_types(g):
            bad(side, i, f"{at}: a group of contacts must name the contact types it reaches "
                         "(Contact type includes any of …).")
    return problems


def group_problems(g: dict[str, Any], cat: Any, fmap: Optional[dict[str, dict[str, dict[str, Any]]]] = None) -> list[str]:
    """What is wrong with a match group: a nested group where the database is
    not read (refused, never run wrongly), too many conditions, then each
    condition (``condition_problems``)."""
    if is_nested(g) and not is_direct(cat):
        return [NESTED_OFF]
    from .audience_sql import MAX_CONDITIONS

    out: list[str] = []
    if len(group_conditions(g)) > MAX_CONDITIONS:
        out.append(f"it holds more than {MAX_CONDITIONS} conditions — split it into two groups.")
    return out + condition_problems(g, fmap if fmap is not None else field_map(cat))


def names_contact_types(g: dict[str, Any]) -> bool:
    """Does every contact the group selects hold one of the named contact
    types? In a nested group the condition must hold for the whole group: on
    the way down, inside "all of" one item is enough, inside "any of" every
    item must name them."""
    def holds(item: Any) -> bool:
        if _is_node(item):
            if "all" in item:
                return any(holds(i) for i in item["all"])
            return bool(item["any"]) and all(holds(i) for i in item["any"])
        return item.get("field") == CONTACT_TYPE_FIELD and item.get("op") == "anyOf" and bool(_as_list(item.get("value")))

    return holds(group_tree(g))


def condition_problems(g: dict[str, Any], fmap: dict[str, dict[str, dict[str, Any]]]) -> list[str]:
    """What is wrong with a match group's conditions — shared with the static
    list's *Add people* search."""
    out: list[str] = []
    conditions = group_conditions(g)
    if not conditions:
        out.append("it has no conditions — add at least one.")
    fields = fmap.get(g.get("type") or "", {})
    for c in conditions:
        f = fields.get(c["field"])
        if not f:
            out.append(f"the field {c['field']!r} is no longer offered for "
                       f"{TYPES.get(g.get('type') or '', {}).get('label', 'records').lower()} — edit or remove the condition.")
            continue
        if c["op"] not in {o for o, _ in OPERATORS[f["family"]]}:
            out.append(f"{f['label']} cannot use that comparison.")
            continue
        if c["op"] in ("in", "notIn", "anyOf", "noneOf") and not _as_list(c["value"]):
            out.append(f"{f['label']} — tick at least one value.")
        if c["op"] in ("contains", "startsWith", "equals") and not str(c["value"] or "").strip():
            out.append(f"{f['label']} — type the text to match.")
        if c["op"] in ("after", "before") and not _date(c["value"]):
            out.append(f"{f['label']} — give a date.")
        if c["op"] in ("lastDays", "olderDays", "atLeast", "atMost") and _number(c["value"]) is None:
            out.append(f"{f['label']} — give a number.")
    return out


def _as_list(v: Any) -> list[str]:
    """A ticked list, or typed text separated by commas ("44113, 44114")."""
    if isinstance(v, list):
        return [str(x).strip() for x in v if x not in (None, "") and str(x).strip()]
    if v in (None, ""):
        return []
    return [x.strip() for x in str(v).split(",") if x.strip()]


def _date(v: Any) -> Optional[str]:
    s = str(v or "").strip()[:10]
    return s if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) else None


def _number(v: Any) -> Optional[float]:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _empty(attr: str) -> dict[str, Any]:
    return {"type": "or", "value": [{"type": "isNull", "attribute": attr},
                                    {"type": "equals", "attribute": attr, "value": ""}]}


def condition_where(cond: dict[str, Any], field: dict[str, Any], *, now: Optional[datetime] = None) -> dict[str, Any]:
    """One condition as an EspoCRM ``where`` clause on the field's own entity
    (the leaf of a link path; ``group_where`` walks the hops)."""
    a, op, v = field.get("leaf") or cond["field"], cond["op"], cond.get("value")
    fam = field["family"]
    if fam == "link":
        a = a + "Id"
        if op == "isEmpty":
            return {"type": "isNull", "attribute": a}
        if op == "isNotEmpty":
            return {"type": "isNotNull", "attribute": a}
        return {"type": op, "attribute": a, "value": _as_list(v)}
    if op == "isEmpty":
        return {"type": "arrayIsEmpty", "attribute": a} if fam == "multi" else _empty(a)
    if op == "isNotEmpty":
        if fam == "multi":
            return {"type": "arrayIsNotEmpty", "attribute": a}
        return {"type": "and", "value": [{"type": "isNotNull", "attribute": a},
                                         {"type": "notEquals", "attribute": a, "value": ""}]}
    if op in ("in", "notIn"):
        return {"type": op, "attribute": a, "value": _as_list(v)}
    if op in ("anyOf", "noneOf"):
        values = _as_list(v)
        real = [x for x in values if x != NO_TYPE]
        # "No type" is an empty list OR a list holding one blank value: on
        # crm-test 14 of 61 untyped Contacts are stored as [""], which
        # arrayIsEmpty does not match (read 10-21-26).
        if op == "anyOf":
            parts = []
            if real:
                parts.append({"type": "arrayAnyOf", "attribute": a, "value": real})
            if NO_TYPE in values:
                parts += [{"type": "arrayIsEmpty", "attribute": a},
                          {"type": "arrayAnyOf", "attribute": a, "value": [""]}]
            return parts[0] if len(parts) == 1 else {"type": "or", "value": parts}
        parts = []
        if real:
            parts.append({"type": "arrayNoneOf", "attribute": a, "value": real})
        if NO_TYPE in values:
            parts += [{"type": "arrayIsNotEmpty", "attribute": a},
                      {"type": "arrayNoneOf", "attribute": a, "value": [""]}]
        return parts[0] if len(parts) == 1 else {"type": "and", "value": parts}
    if op in ("contains", "startsWith", "equals"):
        return {"type": op, "attribute": a, "value": str(v or "").strip()}
    if op in ("after", "before"):
        return {"type": op, "attribute": a, "value": _date(v)}
    if op in ("lastDays", "olderDays"):
        n = int(_number(v) or 0)
        cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=max(n, 0))
        return {"type": "after" if op == "lastDays" else "before", "attribute": a,
                "value": cutoff.strftime("%Y-%m-%d %H:%M:%S")}
    if op == "atLeast":
        return {"type": "greaterThanOrEquals", "attribute": a, "value": _number(v)}
    if op == "atMost":
        return {"type": "lessThanOrEquals", "attribute": a, "value": _number(v)}
    if op == "isTrue":
        return {"type": "isTrue", "attribute": a}
    if op == "isFalse":
        return {"type": "isFalse", "attribute": a}
    raise AudienceError(f"Unknown comparison {op!r}.")


_NOTHING = {"type": "in", "attribute": "id", "value": ["__none__"]}


async def _via_where(client, field: dict[str, Any], clause: dict[str, Any]) -> dict[str, Any]:
    """Walk a link path backwards: the leaf entity's matching ids become a
    filter on the entity before it, and so on to the group's own entity."""
    for hop in reversed(field.get("hops") or []):
        if hop["kind"] == "belongsTo":
            ids = await _ids_matching(client, hop["to"], [clause], cap=VIA_CAP,
                                      too_many=f"{field['label']} matches more than {VIA_CAP:,} linked records "
                                               "— narrow the condition.")
            clause = {"type": "in", "attribute": hop["link"] + "Id", "value": ids} if ids else _NOTHING
        else:  # hasOne: the key sits on the linked record
            key = hop["foreign"] + "Id"
            owners: list[str] = []
            for part in long_lists.split_where([clause]):
                offset = 0
                while True:
                    page = await client.list(hop["to"], select=f"id,{key}", where=part, max_size=_PAGE,
                                             offset=offset)
                    batch = page.get("list", [])
                    owners.extend(r[key] for r in batch if r.get(key))
                    if len(owners) > VIA_CAP:
                        raise AudienceError(f"{field['label']} matches more than {VIA_CAP:,} linked records "
                                            "— narrow the condition.")
                    if len(batch) < _PAGE:
                        break
                    offset += _PAGE
            owners = list(dict.fromkeys(owners))
            clause = {"type": "in", "attribute": "id", "value": owners} if owners else _NOTHING
    return clause


async def group_where(client, group: dict[str, Any], cat: dict[str, Any], *,
                      now: Optional[datetime] = None) -> list[dict[str, Any]]:
    fields = field_map(cat).get(group["type"], {})
    out = []
    for c in group["conditions"]:
        f = fields[c["field"]]
        clause = condition_where(c, f, now=now)
        if f.get("hops"):
            clause = await _via_where(client, f, clause)
        out.append(clause)
    return out


def _conditions_text(group: dict[str, Any], cat: dict[str, Any]) -> str:
    """The conditions as words: "A and B", and for a nested group "A and
    (B or C)" — a set inside another is bracketed."""
    if is_nested(group):
        fields = field_map(cat).get(group["type"], {})

        def node(item: dict[str, Any], top: bool) -> str:
            join = "all" if "all" in item else "any"
            words = [node(i, False) if _is_node(i) else _condition_text(i, fields) for i in item[join]]
            text = (" and " if join == "all" else " or ").join(words)
            return text if top else f"({text})"
        return node(group["tree"], True)
    fields = field_map(cat).get(group["type"], {})
    return " and ".join(_condition_text(c, fields) for c in group["conditions"])


def _condition_text(c: dict[str, Any], fields: dict[str, dict[str, Any]]) -> str:
    # A field the list may no longer use is never named by its internal name.
    f = fields.get(c["field"]) or {"label": "a field that is no longer offered"}
    # The operator's typing hint ("separate with commas") is for the
    # builder, not the sentence.
    words = OPERATORS.get(f.get("family", "")) or [o for family in OPERATORS.values() for o in family]
    op_label = dict(words).get(c["op"], "").split(" (")[0]
    val = c.get("value")
    if c["op"] in ("lastDays", "olderDays"):
        # "within the last N days" with its number in place.
        days = "…" if val in (None, "") else str(val).strip()
        said = op_label.replace("N days", "1 day" if days == "1" else f"{days} days")
        return f"{f['label']} {said}"
    if isinstance(val, str) and c["op"] in ("in", "notIn"):
        val = ", ".join(_as_list(val))
    if isinstance(val, list):
        names = {o["value"]: o["label"] for o in f.get("options") or [] if isinstance(o, dict)}
        val = ", ".join("No type" if x == NO_TYPE else names.get(x, str(x)) for x in val)
    return f"{f['label']} {op_label}" + (f" {val}" if val not in (None, "") else "")


def describe_group(group: dict[str, Any], cat: dict[str, Any], list_names: Optional[dict[str, str]] = None) -> str:
    """The group in one sentence — *who is on it* on the list page, the run
    report and the history line."""
    if group["kind"] == GROUP_LIST:
        name = (list_names or {}).get(group.get("listId") or "", "another list")
        return f"Everyone on the list “{name}”."
    if group["kind"] == GROUP_BUILTIN:
        return BUILTINS.get(group.get("builtin") or "", "A ready-made selection").format(days=group.get("days", 365)) + "."
    if group["kind"] == GROUP_ASSOCIATED:
        names = group.get("names") or {}
        who = ", ".join(names.get(i, "a partner") for i in group.get("partners") or [])
        funders = ", ".join(names.get(i, "a funder") for i in group.get("funders") or [])
        orgs = " and ".join(x for x in (who, (f"the funder{'s' if len(group.get('funders') or []) > 1 else ''} {funders}" if funders else "")) if x)
        why = ""
        if group.get("reasons"):
            why = " (" + " or ".join(ASSOC_REASON_WORDS[r] for r in group["reasons"]) + ")"
        reach = "every contact at each company" if group.get("every") else "the person each tie came through"
        return f"Companies and people associated with {orgs or 'a partner'}{why} — {reach}."
    if group["kind"] == GROUP_ATTENDED:
        names = group.get("names") or {}
        evs = ", ".join(names.get(i, "an event") for i in group.get("events") or [])
        verb = "registered for" if group.get("status") == "registered" else "attended"
        tail = ", and every contact at their company" if group.get("every") else ""
        return f"People who {verb} {evs or 'an event'}{tail}."
    noun = TYPES.get(group["type"], {}).get("label", group["type"] or "records").lower()
    if group["kind"] == GROUP_IMPORT:
        n = len(group.get("values") or [])
        return f"The {noun} a file names ({n:,} row{'' if n == 1 else 's'})."
    cond = _conditions_text(group, cat)
    return (f"{noun[:1].upper()}{noun[1:]} where {cond}." if cond else f"{noun[:1].upper()}{noun[1:]}, no conditions yet.")


def describe_recipe(recipe: dict[str, Any], cat: dict[str, Any],
                    list_names: Optional[dict[str, str]] = None) -> dict[str, list[str]]:
    return {side: [describe_group(g, cat, list_names) for g in recipe.get(side) or []] for side in SIDES}


# --- running ------------------------------------------------------------------------------------

async def _ids_matching(client, entity: str, where: list[dict[str, Any]], *, cap: int = STEP_CAP,
                        too_many: str = "") -> list[str]:
    """The ids that meet ``where``, oldest record first. A filter too long for
    one web address (a condition reached through a link) is asked in parts."""
    parts = long_lists.split_where(where)
    select = "id" if len(parts) == 1 else "id,createdAt"
    out: dict[str, str] = {}
    for part in parts:
        offset = 0
        while True:
            page = await client.list(entity, select=select, where=part, max_size=_PAGE, offset=offset,
                                     order_by="createdAt", order="asc")
            batch = page.get("list", [])
            for r in batch:
                if r.get("id"):
                    out.setdefault(r["id"], str(r.get("createdAt") or ""))
            if len(out) > cap:
                raise AudienceError(too_many or f"This group matches more than {cap:,} records — narrow it.")
            if len(batch) < _PAGE:
                break
            offset += _PAGE
    return list(out) if len(parts) == 1 else sorted(out, key=lambda i: out[i])


async def _ids_matching_within(client, entity: str, where: list[dict[str, Any]], ids: list[str]) -> set[str]:
    """Which of these ids match — a Leave out group tests only the records the
    Include groups found, in batches, so it never hits the cap."""
    if len(long_lists.split_where(where)) > 1:
        # Every batch of ids against every part of a long filter would be
        # hundreds of reads: ask the filter alone and keep the ids named.
        rows = await long_lists.list_all(client, entity, where=where, select="id")
        return {r["id"] for r in rows if r.get("id")} & set(ids)
    out: set[str] = set()
    for i in range(0, len(ids), _ID_BATCH):
        chunk = ids[i:i + _ID_BATCH]
        page = await client.list(entity, select="id", max_size=_PAGE,
                                 where=[{"type": "in", "attribute": "id", "value": chunk}, *where])
        out.update(r["id"] for r in page.get("list", []) if r.get("id"))
    return out


async def _import_ids(client, type_: str, values: list[str]) -> tuple[list[str], int]:
    """The records a pasted file names: CRM ids for every type, email addresses
    for leads and contacts. Returns the ids found and how many rows matched
    nothing."""
    entity = TYPES[type_]["entity"]
    emails = [v.lower() for v in values if "@" in v]
    ids = [v for v in values if "@" not in v]
    found: list[str] = []
    matched_rows = 0
    for i in range(0, len(ids), _ID_BATCH):
        chunk = ids[i:i + _ID_BATCH]
        page = await client.list(entity, select="id", max_size=_PAGE,
                                 where=[{"type": "in", "attribute": "id", "value": chunk}])
        hit = {r["id"] for r in page.get("list", []) if r.get("id")}
        matched_rows += sum(1 for x in chunk if x in hit)
        found.extend(x for x in chunk if x in hit)
    if emails and type_ in ("lead", "contact"):
        attr = "email" if type_ == "lead" else "emailAddress"
        if type_ == "contact":
            # The shared lookup (#136), with CONTACT_DETAILS on: an address a
            # contact holds as a second or an ended value. The read below counts
            # a row as matched by the primary address only; off, it is all
            # there is, as before.
            known = await contact_details.find_people(client, emails=emails, select="id")
            found.extend(c["id"] for c in known.values())
            matched_rows += sum(1 for x in emails if x in known)
            emails = [x for x in emails if x not in known]
        for chunk in long_lists.batches(emails):
            page = await client.list(entity, select=f"id,{attr}", max_size=_PAGE,
                                     where=[{"type": "in", "attribute": attr, "value": chunk}])
            seen = set()
            for r in page.get("list", []):
                found.append(r["id"])
                seen.add(str(r.get(attr) or "").lower())
            matched_rows += sum(1 for x in chunk if x in seen)
    return list(dict.fromkeys(found)), len(values) - matched_rows


def split_key(key: str) -> tuple[str, str]:
    t, _, rid = key.partition(":")
    return t, rid


async def _direct_ids(cat: Any, group: dict[str, Any], *, now: Optional[datetime] = None,
                      within: Optional[list[str]] = None) -> list[str]:
    """A match group's record ids read from the CRM's database (#141). When the
    database does not answer, ``ListUnavailable`` in words: the list is not
    run, and nothing falls back to the other engine (§ 8)."""
    from core import crm_db

    from . import audience_sql

    try:
        return await audience_sql.group_ids(cat.fields_catalogue, group, settings=cat.settings, now=now,
                                            within=within)
    except crm_db.CrmDbError as exc:
        raise ListUnavailable(UNAVAILABLE.format(reason=str(exc).rstrip(".") + ".")) from None


async def match_keys(client, group: dict[str, Any], cat: dict[str, Any], *,
                     now: Optional[datetime] = None) -> list[str]:
    """Every record a match group selects, as keys — an Include group, and the
    static list's *Add people* search. Through the CRM's database where the
    catalogue says so (``is_direct``)."""
    if is_direct(cat):
        await ready_group(cat, group)
        problems = group_problems(group, cat)
        if problems:
            raise AudienceError(problems[0][:1].upper() + problems[0][1:])
        prefix = group["type"] + ":"
        return [prefix + rid for rid in await _direct_ids(cat, group, now=now)]
    if is_nested(group):
        raise AudienceError(NESTED_OFF[:1].upper() + NESTED_OFF[1:])
    where = await group_where(client, group, cat, now=now)
    prefix = group["type"] + ":"
    return [prefix + rid for rid in await _ids_matching(client, TYPES[group["type"]]["entity"], where)]


async def builtin_keys(client, group: dict[str, Any], *, now: Optional[datetime] = None) -> set[str]:
    """A built-in selection's members, as keys. *Dormant clients*: the primary
    contacts of engagements that are all closed, the latest closing more than
    ``days`` ago, who are typed Client — the email kind's old dormant rule."""
    if group.get("builtin") != BUILTIN_DORMANT:
        raise AudienceError("This ready-made selection is no longer offered.")
    from .email import dormant_client_contacts  # local: that module imports this one

    ids = sorted(await dormant_client_contacts(client, int(group.get("days") or 0), now=now))
    contacts = await _by_ids(client, cfg.CONTACT, ids, f"id,{CONTACT_TYPE_FIELD}")
    return {f"contact:{cid}" for cid, c in contacts.items() if "Client" in (c.get(CONTACT_TYPE_FIELD) or [])}


async def _contacts_at(client, company_ids: Iterable[str]) -> set[str]:
    """Every contact whose company is one of these, as keys."""
    ids = sorted({c for c in company_ids if c})
    out: set[str] = set()
    for i in range(0, len(ids), _ID_BATCH):
        offset = 0
        while True:
            page = await client.list(cfg.CONTACT, select="id", max_size=_PAGE, offset=offset,
                                     where=[{"type": "in", "attribute": "accountId", "value": ids[i:i + _ID_BATCH]}])
            batch = page.get("list", [])
            out.update(f"contact:{r['id']}" for r in batch if r.get("id"))
            if len(batch) < _PAGE:
                break
            offset += _PAGE
    return out


async def association_keys(client, group: dict[str, Any]) -> set[str]:
    """The members an *associated* or *attended* group reaches, as keys.

    *Associated*: every partner or funder association on the chosen ones (and
    reasons) — the person the tie came through, or, with *every*, every
    contact at the company; a tie on a company with no person reaches every
    contact there; a tie still on a lead reaches the lead.
    *Attended*: the registrations at the chosen events, attended (or any
    registration but a cancelled one) — the person, and with *every* every
    contact at the company they registered from."""
    from core import partner_links as pl

    keys: set[str] = set()
    companies: set[str] = set()
    if group["kind"] == GROUP_ASSOCIATED:
        if not await pl.available(client):
            raise AudienceError("This CRM does not record partner and funder associations yet.")
        for attr, ids in (("partnerProfileId", group.get("partners")), ("sponsorProfileId", group.get("funders"))):
            for i in range(0, len(ids or []), _ID_BATCH):
                where = [{"type": "in", "attribute": attr, "value": ids[i:i + _ID_BATCH]}]
                if group.get("reasons"):
                    where.append({"type": "in", "attribute": "reason", "value": group["reasons"]})
                offset = 0
                while True:
                    page = await client.list(pl.ENTITY, select="id,companyId,contactId,leadId", where=where,
                                             max_size=_PAGE, offset=offset)
                    batch = page.get("list", [])
                    for r in batch:
                        if r.get("companyId") and (group.get("every") or not r.get("contactId")):
                            companies.add(r["companyId"])
                        if r.get("contactId"):
                            keys.add(f"contact:{r['contactId']}")
                        elif r.get("leadId") and not r.get("companyId"):
                            keys.add(f"lead:{r['leadId']}")
                    if len(batch) < _PAGE:
                        break
                    offset += _PAGE
                    if offset > STEP_CAP:
                        raise AudienceError(f"This group matches more than {STEP_CAP:,} associations — narrow it.")
    else:
        statuses = ["Attended"] if group.get("status") != "registered" else ["Registered", "Attended", "No-show", "Waitlisted"]
        reg_company = await pl.registration_company_available(client)
        select = "id,contactId" + (f",{pl.REG_COMPANY}" if reg_company else "")
        ids = group.get("events") or []
        for i in range(0, len(ids), _ID_BATCH):
            offset = 0
            while True:
                page = await client.list("CEventRegistration", select=select, max_size=_PAGE, offset=offset, where=[
                    {"type": "in", "attribute": "eventId", "value": ids[i:i + _ID_BATCH]},
                    {"type": "in", "attribute": "attendanceStatus", "value": statuses}])
                batch = page.get("list", [])
                for r in batch:
                    if r.get("contactId"):
                        keys.add(f"contact:{r['contactId']}")
                    if group.get("every") and r.get(pl.REG_COMPANY):
                        companies.add(r[pl.REG_COMPANY])
                if len(batch) < _PAGE:
                    break
                offset += _PAGE
                if offset > STEP_CAP:
                    raise AudienceError(f"This group matches more than {STEP_CAP:,} registrations — narrow it.")
    if companies:
        keys |= await _contacts_at(client, companies)
    return keys


async def run_recipe(client, recipe: dict[str, Any], cat: dict[str, Any], *, store=None,
                     now: Optional[datetime] = None, _seen: tuple[str, ...] = ()) -> dict[str, Any]:
    """The union of the Include groups minus the union of the Leave out
    groups; Leave out always wins and groups have no order. Returns ``keys``
    (key → the first Include group that holds it), one report line per group,
    and the totals."""
    await ready(cat, recipe)
    problems = check_recipe(recipe, cat)
    if problems:
        raise AudienceError(problems[0]["message"])
    included: dict[str, int] = {}
    report: list[dict[str, Any]] = []
    names: dict[str, str] = {}
    for i, g in enumerate(recipe["include"], start=1):
        extra: dict[str, Any] = {}
        if g["kind"] == GROUP_LIST:
            other = await _other_list(store, g["listId"], _seen)
            names[other["id"]] = other["name"]
            keys = list((await current_members(client, store, other, cat, _seen=_seen))["keys"])
        elif g["kind"] == GROUP_IMPORT:
            ids, unmatched = await _import_ids(client, g["type"], g.get("values") or [])
            keys = [f"{g['type']}:{rid}" for rid in ids]
            extra["unmatched"] = unmatched
        elif g["kind"] == GROUP_BUILTIN:
            keys = sorted(await builtin_keys(client, g, now=now))
        elif g["kind"] in (GROUP_ASSOCIATED, GROUP_ATTENDED):
            keys = sorted(await association_keys(client, g))
        else:
            keys = await match_keys(client, g, cat, now=now)
        for k in keys:
            included.setdefault(k, i)
        report.append({"side": "include", "group": i, "summary": describe_group(g, cat, names),
                       "count": len(keys), **extra})
    left_out: set[str] = set()
    for i, g in enumerate(recipe["exclude"], start=1):
        extra = {}
        if g["kind"] == GROUP_LIST:
            other = await _other_list(store, g["listId"], _seen)
            names[other["id"]] = other["name"]
            hit = set((await current_members(client, store, other, cat, _seen=_seen))["keys"]) & set(included)
        elif g["kind"] == GROUP_IMPORT:
            ids, unmatched = await _import_ids(client, g["type"], g.get("values") or [])
            hit = {f"{g['type']}:{rid}" for rid in ids} & set(included)
            extra["unmatched"] = unmatched
        elif g["kind"] == GROUP_BUILTIN:
            hit = await builtin_keys(client, g, now=now) & set(included)
        elif g["kind"] in (GROUP_ASSOCIATED, GROUP_ATTENDED):
            hit = await association_keys(client, g) & set(included)
        else:
            prefix = g["type"] + ":"
            of_type = [split_key(k)[1] for k in included if k.startswith(prefix)]
            if is_direct(cat):
                hit = {prefix + rid for rid in await _direct_ids(cat, g, now=now, within=of_type)}
            else:
                where = await group_where(client, g, cat, now=now)
                hit = {prefix + rid for rid in await _ids_matching_within(client, TYPES[g["type"]]["entity"],
                                                                             where, of_type)}
        left_out |= hit
        report.append({"side": "exclude", "group": i, "summary": describe_group(g, cat, names),
                       "count": len(hit), **extra})
    keys = {k: gi for k, gi in included.items() if k not in left_out}
    return {"keys": keys, "groups": report, "included": len(included), "leftOut": len(included) - len(keys),
            "total": len(keys)}


async def _other_list(store, list_id: str, seen: tuple[str, ...]) -> dict[str, Any]:
    if store is None:
        raise AudienceError("Lists of lists need the application database.")
    if list_id in seen:
        raise AudienceError("A list cannot include itself, directly or through another list.")
    if len(seen) >= LIST_DEPTH:
        raise AudienceError(f"Lists may nest at most {LIST_DEPTH} deep.")
    other = await store.get_list(list_id)
    if not other:
        raise AudienceError("A group names a list that no longer exists — choose another.")
    return other


async def reaches(store, start_ids: list[str], target: str, depth: int = 0) -> bool:
    """Does following "everyone on the list" groups from these lists reach
    ``target``? The save refuses a cycle."""
    if depth > LIST_DEPTH:
        return False
    for lid in start_ids:
        if lid == target:
            return True
        row = await store.get_list(lid)
        if row and await reaches(store, referenced_lists(normalise_recipe(row["recipe"])), target, depth + 1):
            return True
    return False


async def current_members(client, store, row: dict[str, Any], cat: dict[str, Any], *,
                          _seen: tuple[str, ...] = ()) -> dict[str, Any]:
    """The list as a campaign would send to it now: a static list's people
    added by hand (rulings 91, 94 — never run, never empty by mistake), a
    dynamic list's search run now."""
    if row["kind"] == KIND_STATIC:
        rows = await store.member_rows(row["id"])
        keys = {r["target_key"]: 0 for r in rows if r.get("state") == STATE_IN}
        return {"keys": keys, "groups": [], "total": len(keys), "frozen": True}
    result = await run_recipe(client, normalise_recipe(row["recipe"]), cat, store=store,
                              _seen=(*_seen, row["id"]))
    return {**result, "frozen": False}


async def copy_to_static(client, store, row: dict[str, Any], cat: dict[str, Any], *, name: str,
                         actor: str) -> tuple[dict[str, Any], int]:
    """*Copy current members to a new static list* (ruling 93): the members as
    they are now — a dynamic list is run for it — as hand rows on a new static
    list. The campaigns stay on the original."""
    members = await current_members(client, store, row, cat)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    new = await store.copy_list(name=name, notes=f"Copied from \"{row['name']}\" on {stamp}.",
                                keys=list(members["keys"]), actor=actor)
    return new, members["total"]


# --- per channel: how many a list reaches (ruling 98's top line) -------------------------------

#: The channels the list page counts, in its order. Calls are a campaign kind
#: of their own and are not on the top line.
COUNT_CHANNELS = ((cfg.KIND_EMAIL, "Email"), (cfg.KIND_SMS, "Text"), (cfg.KIND_POSTCARD, "Postcard"))


async def channel_counts(client, keys: Iterable[str]) -> list[dict[str, Any]]:
    """For each channel, how many the members reach after every send-time
    check — ``resolve_targets`` run per kind and read as its count only.
    Computed on demand, never stored."""
    keys = list(keys)
    out = []
    for kind, label in COUNT_CHANNELS:
        resolved = await resolve_targets(client, kind, keys)
        out.append({"channel": kind, "label": label, "count": len(resolved["targets"]),
                    "skipped": sum(s["count"] for s in resolved["skipped"])})
    return out


#: Each channel's letter in a member's stored reach (§ 7e.14).
REACH_LETTERS = {cfg.KIND_EMAIL: "e", cfg.KIND_SMS: "t", cfg.KIND_POSTCARD: "p"}
#: The View page's channel filter → the letter it needs ("none": no letter).
REACH_FILTERS = {"email": "e", "text": "t", "postcard": "p", "none": ""}


async def count_list(client, keys: Iterable[str]) -> dict[str, Any]:
    """The stored counts (ruling 131): the members, how many people each
    channel reaches after every send-time check, how many members reach
    nobody, and each member's reach as letters. Three ``resolve_targets``
    runs, the same as a send would make."""
    keys = list(keys)
    counts: dict[str, Any] = {"people": len(keys)}
    reach: dict[str, str] = {k: "" for k in keys}
    for kind, label in COUNT_CHANNELS:
        resolved = await resolve_targets(client, kind, keys)
        counts[label.lower()] = len(resolved["targets"])
        letter = REACH_LETTERS[kind]
        for k in resolved.get("reachedMembers") or ():
            if k in reach:
                reach[k] += letter
    counts["notReachable"] = sum(1 for v in reach.values() if not v)
    return {"counts": counts, "reach": reach}


# --- showing members -------------------------------------------------------------------------

def used_fields(recipe: dict[str, Any]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for _side, _i, g in groups(recipe):
        for c in g.get("conditions") or []:
            lst = out.setdefault(g.get("type") or "", [])
            if c.get("field") and c["field"] not in lst:
                lst.append(c["field"])
    return out


async def describe_members(client, keys: list[str], recipe: dict[str, Any], cat: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per key: its type, name and the values of the curated fields
    the recipe used — nothing else (§ 7c.4, who sees what). A field reached
    through a link shows no value here; a direct field shows on its own record
    type. A record the CRM no longer holds is flagged, never dropped."""
    used = used_fields(recipe)
    fmap = field_map(cat)
    by_type: dict[str, list[str]] = {}
    for k in keys:
        t, rid = split_key(k)
        by_type.setdefault(t, []).append(rid)
    found: dict[str, dict[str, Any]] = {}
    for t, ids in by_type.items():
        if t not in TYPES:
            continue
        cols = []
        for f in used.get(t, []):
            info = fmap.get(t, {}).get(f)
            if info and not info.get("hops"):
                cols.append(f + "Name" if info["family"] == "link" else f)
        select = ",".join(dict.fromkeys(["id", *NAME_FIELDS[t].split(","), *cols]))
        for i in range(0, len(ids), _ID_BATCH):
            page = await client.list(TYPES[t]["entity"], select=select, max_size=_PAGE,
                                     where=[{"type": "in", "attribute": "id", "value": ids[i:i + _ID_BATCH]}])
            for r in page.get("list", []):
                found[f"{t}:{r['id']}"] = r
    out = []
    for k in keys:
        t, rid = split_key(k)
        r = found.get(k)
        if not r:
            out.append({"key": k, "type": t, "id": rid, "name": "(no longer in the CRM)", "missing": True,
                        "values": {}})
            continue
        name = (r.get("businessName") or r.get("name") or "") if t == "lead" else (r.get("name") or "")
        values = {}
        for f in used.get(t, []):
            info = fmap.get(t, {}).get(f)
            if info and not info.get("hops"):
                v = r.get(f + "Name") if info["family"] == "link" else r.get(f)
                values[info["label"]] = ", ".join(map(str, v)) if isinstance(v, list) else v
        out.append({"key": k, "type": t, "id": rid, "name": name, "missing": False, "values": values})
    return out


#: The View page's extra columns (§ 7e.14), per record type: the CRM field for
#: each. A client, partner or funder shows its name alone.
DETAIL_FIELDS = {
    "lead": {"email": "email", "phone": "phone", "city": "mailingAddressCity", "status": "leadStatus",
             "company": "businessName", "activity": "modifiedAt"},
    "contact": {"email": "emailAddress", "phone": "phoneNumber", "city": "addressCity",
                "status": "cFunnelStage", "company": "accountName", "activity": "modifiedAt"},
}


async def describe_details(client, keys: list[str]) -> dict[str, dict[str, Any]]:
    """key → the View page's extra columns, read as the signed-in user so the
    CRM's own field rules decide what shows. A type the user may not read
    comes back without details, never as an error."""
    out: dict[str, dict[str, Any]] = {}
    by_type: dict[str, list[str]] = {}
    for k in keys:
        t, rid = split_key(k)
        if t in DETAIL_FIELDS:
            by_type.setdefault(t, []).append(rid)
    for t, ids in by_type.items():
        fields = DETAIL_FIELDS[t]
        select = ",".join(["id", *fields.values()])
        try:
            found = await _by_ids(client, TYPES[t]["entity"], ids, select)
        except EspoError:
            continue
        for rid, r in found.items():
            out[f"{t}:{rid}"] = {col: r.get(f) for col, f in fields.items()}
    return out


# --- recipients, per channel (§ 7c.2) -----------------------------------------------------------

CONTACT_SELECT = (
    f"id,name,firstName,lastName,emailAddress,emailAddressIsOptedOut,emailAddressIsInvalid,"
    f"cMarketingOptIn,phoneNumber,phoneNumberIsOptedOut,doNotCall,cSmsOptIn,{CONTACT_TYPE_FIELD},"
    f"cFunnelStage,accountId,addressStreet,addressCity,addressState,addressPostalCode,addressCountry"
)
ACCOUNT_SELECT = ("id,name,cFunnelStage,billingAddressStreet,billingAddressCity,billingAddressState,"
                  "billingAddressPostalCode,billingAddressCountry")
#: Per organisation type: its primary contact's id attribute, its contacts
#: relationship, and where its company is (ruling 59, § 7c.2).
ORG_SHAPE = {
    "client": {"primary": "primaryEngagementContactId", "contacts": "engagementContacts",
               "select": "id,name,primaryEngagementContactId,clientOrganizationId,engagementClientId"},
    "partner": {"primary": "primaryPartnercontactId", "contacts": "contacts",
                "select": "id,name,primaryPartnercontactId,partnerCompanyId"},
    "funder": {"primary": "sponsorContactId", "contacts": "sponsorContacts",
               "select": "id,name,sponsorContactId,sponsorCompanyId"},
}
SKIP = {
    "missing": "no longer in the CRM",
    "exit": "the lead has left (an exit is set)",
    "disqualified": "the lead is Disqualified",
    "no_address": "no usable mailing address",
    "carded": "already sent a postcard (one card per business)",
    "no_contact": "a lead with no Contact yet — only a Contact can be emailed or texted",
    "no_primary": "no primary contact on the record",
    "no_contacts": "no contacts on the record",
    "no_consent": "no consent for this channel",
    "no_email": "no usable email address",
    "member_no_cbm_email": "a chapter member with no chapter email address",
    "no_phone": "no usable phone number",
    "do_not_call": "do not call, or the phone is opted out",
    "declined": "declined a call before",
    "duplicate": "the same person or address is already on the list",
}


async def _by_ids(client, entity: str, ids: list[str], select: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    ids = list(dict.fromkeys(i for i in ids if i))
    for i in range(0, len(ids), _ID_BATCH):
        page = await client.list(entity, select=select, max_size=_PAGE,
                                 where=[{"type": "in", "attribute": "id", "value": ids[i:i + _ID_BATCH]}])
        for r in page.get("list", []):
            out[r["id"]] = r
    return out


async def cbm_emails(client, contact_ids: list[str]) -> dict[str, str]:
    """Contact id → the chapter email address on that member's mentor profile."""
    out: dict[str, str] = {}
    ids = list(dict.fromkeys(i for i in contact_ids if i))
    for i in range(0, len(ids), _ID_BATCH):
        try:
            page = await client.list("CMentorProfile", select="id,cbmEmail,contactRecordId", max_size=_PAGE,
                                     where=[{"type": "in", "attribute": "contactRecordId",
                                             "value": ids[i:i + _ID_BATCH]}])
        except EspoError as exc:
            log.warning("audience: mentor profiles unreadable for cbmEmail: %s", exc)
            return out
        for r in page.get("list", []):
            if r.get("contactRecordId") and (r.get("cbmEmail") or "").strip():
                out[r["contactRecordId"]] = r["cbmEmail"].strip()
    return out


def is_member(contact: dict[str, Any]) -> bool:
    return bool(MEMBER_TYPES & set(contact.get(CONTACT_TYPE_FIELD) or []))


def email_consented(c: dict[str, Any]) -> bool:
    return bool(c.get("cMarketingOptIn")) and not c.get("emailAddressIsOptedOut")


async def address_for_email(client, contact: dict[str, Any]) -> Optional[str]:
    """The address a campaign email goes to: a chapter member's cbmEmail, else
    the Contact's own usable address. None when there is none."""
    if is_member(contact):
        return (await cbm_emails(client, [contact["id"]])).get(contact["id"])
    if contact.get("emailAddress") and not contact.get("emailAddressIsInvalid"):
        return contact["emailAddress"].strip()
    return None


def _company_address(c: dict[str, Any]) -> Address:
    return Address(name=c.get("name") or "", line1=c.get("billingAddressStreet") or "",
                   city=c.get("billingAddressCity") or "", state=c.get("billingAddressState") or "",
                   postal_code=c.get("billingAddressPostalCode") or "",
                   country=c.get("billingAddressCountry") or "US")


def contact_address(c: dict[str, Any]) -> Address:
    return Address(name=c.get("name") or "", line1=c.get("addressStreet") or "",
                   city=c.get("addressCity") or "", state=c.get("addressState") or "",
                   postal_code=c.get("addressPostalCode") or "", country=c.get("addressCountry") or "US")


async def _org_records(client, keys: list[str]) -> dict[str, dict[str, Any]]:
    """Client / partner / funder records by key, with their company id
    resolved (a client's through its client profile when the engagement has
    no company of its own)."""
    out: dict[str, dict[str, Any]] = {}
    for t in ORG_TYPES:
        ids = [split_key(k)[1] for k in keys if k.startswith(t + ":")]
        if not ids:
            continue
        rows = await _by_ids(client, TYPES[t]["entity"], ids, ORG_SHAPE[t]["select"])
        if t == "client":
            need = [r["engagementClientId"] for r in rows.values()
                    if not r.get("clientOrganizationId") and r.get("engagementClientId")]
            via: dict[str, str] = {}
            for i in range(0, len(need), _ID_BATCH):
                page = await client.list(cfg.ACCOUNT, select="id,cClientProfileId", max_size=_PAGE,
                                         where=[{"type": "in", "attribute": "cClientProfileId",
                                                 "value": need[i:i + _ID_BATCH]}])
                for a in page.get("list", []):
                    if a.get("cClientProfileId"):
                        via[a["cClientProfileId"]] = a["id"]
            for r in rows.values():
                r["_companyId"] = r.get("clientOrganizationId") or via.get(r.get("engagementClientId") or "")
        else:
            attr = "partnerCompanyId" if t == "partner" else "sponsorCompanyId"
            for r in rows.values():
                r["_companyId"] = r.get(attr)
        for rid, r in rows.items():
            out[f"{t}:{rid}"] = r
    return out


async def _org_people(client, key: str, rec: dict[str, Any], every: bool) -> list[str]:
    t, rid = split_key(key)
    shape = ORG_SHAPE[t]
    ids = [rec[shape["primary"]]] if rec.get(shape["primary"]) else []
    if every:
        try:
            page = await client.list_related(TYPES[t]["entity"], rid, shape["contacts"], select="id", max_size=_PAGE)
            ids += [r["id"] for r in page.get("list", []) if r.get("id")]
        except EspoError as exc:
            log.warning("audience: contacts of %s unreadable: %s", key, exc)
    return list(dict.fromkeys(ids))


async def resolve_targets(client, kind: str, keys: Iterable[str], *, every_contact: bool = False) -> dict[str, Any]:
    """The list's members as the targets ``kind``'s ``build_list`` writes as
    Planned touches, with every send-time check applied and each skip counted
    by reason. The target dicts are the shapes each kind's own selection
    produces."""
    from . import calls, postcard  # local: those modules import nothing from here

    keys = list(keys)
    lead_ids = [split_key(k)[1] for k in keys if k.startswith("lead:")]
    leads = await _by_ids(client, cfg.PROSPECT, lead_ids, cfg.PROSPECT_SELECT)
    orgs = await _org_records(client, [k for k in keys if split_key(k)[0] in ORG_TYPES])

    skipped: Counter = Counter()
    targets: list[dict[str, Any]] = []
    seen: set[str] = set()
    # The member keys this channel reaches (§ 7e.14): a member whose person or
    # card another member already took is reached too — the send covers it.
    reached: set[str] = set()

    def take(t: dict[str, Any], dedupe: str, member: Optional[str] = None) -> None:
        if member:
            reached.add(member)
        if t["key"] in seen or dedupe in seen:
            skipped["duplicate"] += 1
            return
        seen.add(t["key"]); seen.add(dedupe)
        targets.append(t)

    def lead_ok(p: dict[str, Any]) -> bool:
        if p.get("sideExit"):
            skipped["exit"] += 1
            return False
        if p.get("leadStatus") == cfg.LEAD_DISQUALIFIED:
            skipped["disqualified"] += 1
            return False
        return True

    if kind == cfg.KIND_POSTCARD:
        carded = await postcard._carded_targets(client)
        contact_ids = [split_key(k)[1] for k in keys if k.startswith("contact:")]
        contacts = await _by_ids(client, cfg.CONTACT, contact_ids, CONTACT_SELECT)
        left = await _left(client, contact_ids)
        account_ids = [c.get("accountId") for c in contacts.values()] + [o.get("_companyId") for o in orgs.values()]
        accounts = await _by_ids(client, cfg.ACCOUNT, [a for a in account_ids if a], ACCOUNT_SELECT)

        def card_to_company(acct: Optional[dict[str, Any]], member: str) -> bool:
            if not acct or not _company_address(acct).is_complete():
                return False
            address = _company_address(acct)
            take({"key": f"company:{acct['id']}", "kind": "company", "id": acct["id"],
                  "name": acct.get("name") or "", "address": address, "stage": acct.get("cFunnelStage")},
                 _card_key(address), member)
            return True

        for k in keys:
            t, rid = split_key(k)
            if t == "lead":
                p = leads.get(rid)
                if not p:
                    skipped["missing"] += 1
                    continue
                if not lead_ok(p):
                    continue
                if f"prospect:{rid}" in carded or (p.get("promotedCompanyId")
                                                  and f"company:{p['promotedCompanyId']}" in carded):
                    skipped["carded"] += 1
                    continue
                address = postcard._prospect_address(p)
                if p.get("addressStatus") != cfg.ADDRESS_USABLE or not address.is_complete():
                    skipped["no_address"] += 1
                    continue
                take({"key": f"prospect:{rid}", "kind": "prospect", "id": rid,
                      "name": p.get("businessName") or p.get("name") or "", "address": address,
                      "stage": p.get("leadStatus")}, _card_key(address), k)
            elif t == "contact":
                c = contacts.get(rid)
                if not c:
                    skipped["missing"] += 1
                    continue
                if rid in left:
                    skipped["exit"] += 1
                    continue
                if card_to_company(accounts.get(c.get("accountId") or ""), k):
                    continue
                address = contact_address(c)
                if not address.is_complete():
                    skipped["no_address"] += 1
                    continue
                take({"key": f"contact:{rid}", "kind": "contact", "id": rid, "name": c.get("name") or "",
                      "address": address, "stage": c.get("cFunnelStage")}, _card_key(address), k)
            elif t in ORG_TYPES:
                # Ruling 68: a card reached through a client, partner or funder
                # is limited by this campaign alone (the de-duplication here).
                o = orgs.get(k)
                if not o:
                    skipped["missing"] += 1
                    continue
                if not card_to_company(accounts.get(o.get("_companyId") or ""), k):
                    skipped["no_address"] += 1
        return {"targets": targets, "skipped": _skips(skipped), "reachedMembers": reached}

    # The person channels: every member as the people it stands for.
    persons: list[tuple[str, Any]] = []   # (member key, contact id | {"_lead": lead})
    for k in keys:
        t, rid = split_key(k)
        if t == "lead":
            p = leads.get(rid)
            if not p:
                skipped["missing"] += 1
                continue
            if not lead_ok(p):
                continue
            if p.get("promotedContactId"):
                persons.append((k, p["promotedContactId"]))
            elif kind == cfg.KIND_CALL and p.get("phone"):
                persons.append((k, {"_lead": p}))
            else:
                skipped["no_contact" if kind != cfg.KIND_CALL else "no_phone"] += 1
        elif t == "contact":
            persons.append((k, rid))
        elif t in ORG_TYPES:
            o = orgs.get(k)
            if not o:
                skipped["missing"] += 1
                continue
            people = await _org_people(client, k, o, every_contact)
            if not people:
                skipped["no_contacts" if every_contact else "no_primary"] += 1
                continue
            persons.extend((k, cid) for cid in people)
    contact_ids = [p for _, p in persons if isinstance(p, str)]
    contacts = await _by_ids(client, cfg.CONTACT, contact_ids, CONTACT_SELECT)
    left = await _left(client, contact_ids)
    resolved: list[tuple[str, dict[str, Any]]] = []
    for k, p in persons:
        if isinstance(p, dict):
            resolved.append((k, p))
            continue
        c = contacts.get(p)
        if not c:
            skipped["missing"] += 1
            continue
        if p in left:
            skipped["exit"] += 1
            continue
        resolved.append((k, c))

    if kind == cfg.KIND_EMAIL:
        cbm = await cbm_emails(client, [c["id"] for _, c in resolved if c.get("id") and is_member(c)])
        for k, c in resolved:
            if not email_consented(c):
                skipped["no_consent"] += 1
                continue
            if is_member(c):
                email = cbm.get(c["id"])
                if not email:
                    skipped["member_no_cbm_email"] += 1
                    continue
            else:
                email = (c.get("emailAddress") or "").strip()
                if not email or c.get("emailAddressIsInvalid"):
                    skipped["no_email"] += 1
                    continue
            take({"key": f"contact:{c['id']}", "kind": "contact", "id": c["id"], "name": c.get("name") or "",
                  "email": email, "first": c.get("firstName") or "", "last": c.get("lastName") or "",
                  "stage": c.get("cFunnelStage")}, "email:" + email.lower(), k)
    elif kind == cfg.KIND_SMS:
        for k, c in resolved:
            if c.get("_lead"):
                skipped["no_contact"] += 1
                continue
            if not c.get("cSmsOptIn"):
                skipped["no_consent"] += 1
                continue
            phone = e164_or_none(c.get("phoneNumber"))
            if not phone or c.get("phoneNumberIsOptedOut"):
                skipped["no_phone"] += 1
                continue
            take({"key": f"contact:{c['id']}", "kind": "contact", "id": c["id"], "name": c.get("name") or "",
                  "phone": phone, "stage": c.get("cFunnelStage")}, "phone:" + phone, k)
    elif kind == cfg.KIND_CALL:
        declined = await calls.declined_targets(client)
        for k, c in resolved:
            lead = c.get("_lead")
            if lead:
                key = f"prospect:{lead['id']}"
                if key in declined:
                    skipped["declined"] += 1
                    continue
                take({"key": key, "kind": "prospect", "id": lead["id"],
                      "name": lead.get("businessName") or lead.get("name") or "", "phone": lead["phone"],
                      "stage": lead.get("leadStatus")}, "phone:" + str(lead["phone"]), k)
                continue
            key = f"contact:{c['id']}"
            if key in declined or (k.startswith("lead:") and f"prospect:{split_key(k)[1]}" in declined):
                skipped["declined"] += 1
                continue
            if c.get("doNotCall") or c.get("phoneNumberIsOptedOut"):
                skipped["do_not_call"] += 1
                continue
            phone = c.get("phoneNumber")
            if not phone and k.startswith("lead:"):
                phone = (leads.get(split_key(k)[1]) or {}).get("phone")
            if not phone:
                skipped["no_phone"] += 1
                continue
            take({"key": key, "kind": "contact", "id": c["id"], "name": c.get("name") or "",
                  "phone": phone, "stage": c.get("cFunnelStage")}, "phone:" + str(phone), k)
    else:
        raise AudienceError(f"A {kind} campaign does not send to a list.")
    return {"targets": targets, "skipped": _skips(skipped), "reachedMembers": reached}


async def _left(client, contact_ids: list[str]) -> set[str]:
    """Contacts whose lead has left: they stopped with it (the existing call /
    text rule)."""
    left: set[str] = set()
    ids = list(dict.fromkeys(contact_ids))
    for i in range(0, len(ids), _ID_BATCH):
        page = await client.list(cfg.PROSPECT, select="id,sideExit,promotedContactId", max_size=_PAGE, where=[
            {"type": "in", "attribute": "promotedContactId", "value": ids[i:i + _ID_BATCH]},
            {"type": "isNotNull", "attribute": "sideExit"}])
        left.update(p["promotedContactId"] for p in page.get("list", []) if p.get("promotedContactId"))
    return left


def _card_key(address: Address) -> str:
    """One card per name at an address: two businesses in one building are two
    cards; the same business twice is one."""
    from .postcard import address_text
    return "addr:" + f"{address.name}|{address_text(address)}".lower()


def _skips(counter: Counter) -> list[dict[str, Any]]:
    return [{"reason": SKIP.get(r, r), "code": r, "count": n} for r, n in counter.most_common() if n]


def audience_result(audience: dict[str, Any]) -> dict[str, Any]:
    """What a build reports about the list it sent to — the sign-off screen's
    members, reached and skip reasons (§ 7c.4)."""
    return {"list": audience["list"], "members": audience["members"],
            "reached": len(audience["targets"]), "skipped": audience["skipped"],
            "everyContact": audience.get("everyContact", False)}


async def audience_for_build(client, store, settings: Settings, campaign: dict[str, Any]) -> Optional[dict[str, Any]]:
    """What a campaign build sends to when the campaign names a list: the
    targets, the skips and the summary. None when it names none (the kind's
    own rule then applies, as before § 7c)."""
    if not getattr(settings, "campaign_lists", False) or store is None:
        return None
    chosen = await store.get_campaign_audience(campaign["id"])
    if not chosen:
        return None
    row = await store.get_list(chosen["list_id"])
    if not row:
        raise AudienceError("The campaign's list no longer exists — choose another.")
    every = bool(chosen.get("include_every_contact"))
    cat = await catalogue(client, settings)
    members = await current_members(client, store, row, cat)
    resolved = await resolve_targets(client, campaign.get("campaignKind") or cfg.KIND_POSTCARD, members["keys"],
                                     every_contact=every)
    skipped_total = sum(s["count"] for s in resolved["skipped"])
    summary = (f"The {row['kind']} list \"{row['name']}\" (version {row['version']}): "
               f"{members['total']} members, {len(resolved['targets'])} reached, {skipped_total} skipped"
               + (", every contact on each client, partner or funder." if every else "."))
    return {"list": {"id": row["id"], "name": row["name"], "kind": row["kind"], "version": row["version"]},
            "members": members["total"], "targets": resolved["targets"], "skipped": resolved["skipped"],
            "summary": summary, "everyContact": every}
