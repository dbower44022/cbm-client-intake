"""The Details tab — a metadata-driven, editable view of the org records behind
a session parent (the company Account, the Client/Partner/Sponsor profile, and
each related contact).

Rather than hand-curate ~100 fields per entity, the field set is read live from
EspoCRM metadata (``entityDefs.{Entity}.fields``) and filtered to the editable
scalar fields, so it stays correct as the CRM schema evolves. Every read/write
runs as the logged-in user, so EspoCRM enforces their ACL.
"""

from __future__ import annotations

from core import contact_details, engagement_close

from core.branding import abbr

import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from assignments.service import ACCOUNT
from core.espo import EspoError
from core.member_kinds import is_member_contact
from core.phone import to_e164

from .config import CONTACT, MENTOR_PROFILE, DomainConfig
from .service import (
    comanager_link_available as _svc_comanager_available,
    record_contacts as _svc_record_contacts,
    SessionClient,
    SessionError,
    _find_or_create_company,
    _quick_add_team_ids,
    _is_forbidden,
    company_id_attr,
    fill_company_fallback,
)

log = logging.getLogger("cbm_intake.sessions.details")

# Field types we render as editable inputs (mapped to the frontend field editor).
_TYPE_MAP = {
    "varchar": "varchar", "url": "varchar", "phone": "varchar", "email": "varchar",
    "text": "text",
    "enum": "enum", "multiEnum": "multiEnum",
    "bool": "bool", "int": "int", "float": "int",
    "date": "date", "datetime": "datetime", "datetimeOptional": "datetime",
    "wysiwyg": "wysiwyg",
}
# Types shown in the read view but NOT editable here (computed / composite).
_READONLY_TYPES = {"currency", "currencyConverted", "foreign"}
# Field names that are plumbing, never shown. (`name` IS in the spec for
# entities where it's a plain varchar — the Edit Company form edits it; Contact's
# personName-typed `name` falls out via _TYPE_MAP and is shown via first/last.)
_SYSTEM_FIELDS = {
    "id", "deleted", "createdAt", "modifiedAt", "streamUpdatedAt",
    "createdBy", "modifiedBy", "createdById", "modifiedById",
    "assignedUser", "assignedUsers", "assignedUserId", "assignedUsersIds",
    "teams", "teamsIds", "hasPortalUser", "portalUser", "originalLead",
    "emailAddressData", "phoneNumberData", "addressMap", "billingAddressMap",
    "shippingAddressMap",
}
_SKIP_SUFFIX = ("IsInvalid", "IsOptedOut", "IsInactive", "AnyId", "Map")
# Per-entity hidden fields, on top of the generic filters. CEngagement.description
# holds Client Administration's internal process notes (the /assignments grid's
# click-to-edit Notes column) — staff-only by design, so it must neither render
# nor be writable in the session tools' Details view. CPartnerProfile.description
# holds the partner intake form's enum-drift triage note (Doug's 2026-07-18
# ruling: not shown when editing a partner — `partnerNotes` is THE notes field).
_ENTITY_EXCLUDED: dict[str, frozenset[str]] = {
    # lastContactDate is auto-maintained (advanced on outbound email / recorded
    # session — service.touch_last_contact), so it is not hand-editable here; it
    # still shows on the Overview rail and the grids.
    "CEngagement": frozenset({"description", "lastContactDate"}),
    "CPartnerProfile": frozenset({"description"}),
}
_PREFIX_C = re.compile(r"^c(?=[A-Z])")

# Curated LINK fields exposed as pickers in the edit forms. The metadata-driven
# spec deliberately covers scalars only, so a belongsTo link renders nowhere
# unless listed here (Doug's 2026-07-22 report: no way to set an engagement's
# referring partner in the app — the values on record were set in the EspoCRM
# UI). Each entry: (link name, label, foreign entity). The editor is a select
# over the foreign records the user can read (``linkOptions`` on the payload,
# best-effort); the write goes through ``{name}Id`` ("" clears the link).
_ENTITY_LINK_FIELDS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "CEngagement": (("referringPartner", "Referring partner", "CPartnerProfile"),),
    # The partner's manager (Doug's 2026-08-13 report: no way to re-assign it in
    # Partner Management). ``CPartnerProfile.partnerManager`` is the belongsTo
    # whose reverse is ``CMentorProfile.managedPartners`` — i.e. the very link
    # that decides whose partner this is, so it was the one relationship the app
    # showed in the grid but could not change.
    # The partner's COMPANY, and the funder's below it (Doug, 2026-08-16). Until
    # now nothing in the app could set ``partnerCompany`` / ``sponsorCompany``:
    # a record that arrived without one — hand-made in the CRM, or emptied by the
    # old one-to-one link moving the Account to a duplicate — showed "(details)"
    # on the Overview, no Company section on this tab, and no way to fix either.
    # Marked ``creatable`` by :func:`_field_spec` because picking is not enough:
    # three of the four affected records on prod had no Account to pick.
    "CPartnerProfile": (
        ("partnerCompany", "Company", ACCOUNT),
        ("partnerManager", "Partner manager", MENTOR_PROFILE),
    ),
    # The funder's manager — the same gap, same fix (Doug, 2026-08-13). The CRM
    # link is ``cBMSponsorManager`` (reverse: ``CMentorProfile.managedSponsors``);
    # the label says "Funder" because that is this domain's display wording, the
    # entity and field names stay CSponsorProfile/sponsor.
    "CSponsorProfile": (
        ("sponsorCompany", "Company", ACCOUNT),
        ("cBMSponsorManager", "Funder manager", MENTOR_PROFILE),
    ),
}

# Label overrides where the humanized CRM field name misleads. ``partnerEmail``
# is an EspoCRM *foreign* field (read-only by definition) mirroring
# ``primaryPartnercontact.emailAddress`` — it reads like an editable partnership
# field that mysteriously can't be edited (Doug's 2026-07-24 question), so name
# what it actually is. It's changed by editing the contact.
_FIELD_LABELS: dict[str, dict[str, str]] = {
    "CPartnerProfile": {"partnerEmail": "Primary contact email"},
}

# The client business profile's Go To Market Date (Doug's ruling 12-13-26, F1):
# a date field the CRM may not have yet, so it is offered only where the
# entity's metadata holds it, like every field of this tab.
GO_TO_MARKET = "goToMarketDate"
# One line of help shown under a field (UI-28), in the member's words.
_FIELD_HELP: dict[str, dict[str, str]] = {
    "CClientProfile": {
        GO_TO_MARKET: "The first day the business offered its products in the market.",
    },
}
# Date fields that record something that has happened, so a date after today
# is refused, on the page at the click and here on the save. The words are the
# message the member sees.
_NOT_AFTER_TODAY: dict[str, dict[str, str]] = {
    "CClientProfile": {
        GO_TO_MARKET: ("Go To Market Date is the first day the business offered its "
                       "products in the market, so it cannot be after today. Leave it "
                       "empty for a business that has not launched."),
    },
}
# A contact's birthday (Contact.cBirthday, the field My Profile edits; ruling
# F2) is shown and edited for a record's own contacts, never on the chapter's
# members listed on the CBM contacts card: a member's birthday has one edit
# place, My Profile.
BIRTHDAY = "cBirthday"
_MEMBER_CONTACT_HIDDEN = frozenset({BIRTHDAY})
# Field types whose stored value reads back exactly as written, so a write the
# CRM dropped (a role's field rule answers HTTP 200 and stores nothing) can be
# told from a write it kept. Text is left out: the CRM tidies it on the way in.
_READ_BACK_TYPES = frozenset({"date", "bool", "enum"})


def _latest_today() -> str:
    """Today's date in the time zone furthest ahead, so a member east of the
    server is never refused their own today."""
    return (datetime.now(timezone.utc) + timedelta(hours=14)).date().isoformat()


def _label(name: str) -> str:
    """A human label from a CRM field name (camelCase → Title Case, custom-field
    ``c``/``cBM`` prefixes handled): ``cBMValueProvided`` → "CBM Value Provided",
    ``cIndustrySector`` → "Industry Sector", ``partnershipStartDate`` →
    "Partnership Start Date"."""
    if name.startswith("cBM"):
        name = abbr() + " " + name[3:]
    else:
        name = _PREFIX_C.sub("", name)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s).strip()
    s = s.replace("Linked In", "LinkedIn")  # brand name, not two words
    return (s[0].upper() + s[1:]) if s else name


def _field_spec(meta_fields: dict[str, Any], entity: str = "") -> list[dict[str, Any]]:
    """Editable/readonly field descriptors for an entity, from its metadata."""
    excluded = _ENTITY_EXCLUDED.get(entity, frozenset())
    labels = _FIELD_LABELS.get(entity, {})
    spec: list[dict[str, Any]] = []
    for name, fdef in meta_fields.items():
        if name in _SYSTEM_FIELDS or name in excluded or name.endswith(_SKIP_SUFFIX):
            continue
        if not isinstance(fdef, dict):
            continue
        ctype = fdef.get("type")
        label = labels.get(name) or _label(name)
        if ctype in _TYPE_MAP:
            item = {"name": name, "label": label, "type": _TYPE_MAP[ctype], "editable": True}
            if ctype == "phone":
                item["phone"] = True  # EspoCRM only accepts E.164 — normalized on save
            opts = fdef.get("options")
            if isinstance(opts, list):
                item["options"] = [o for o in opts if o != ""]
            if name in _FIELD_HELP.get(entity, {}):
                item["help"] = _FIELD_HELP[entity][name]
            if name in _NOT_AFTER_TODAY.get(entity, {}) and ctype == "date":
                item["notAfterToday"] = _NOT_AFTER_TODAY[entity][name]
            spec.append(item)
        elif ctype in _READONLY_TYPES:
            item = {"name": name, "label": label, "type": "readonly", "editable": False}
            # A read-only mirror of an email address still gets the product-wide
            # click-to-compose treatment (no bare mailto anywhere in the staff
            # UIs) — flagged for the frontend renderer.
            if fdef.get("field") == "emailAddress" or "email" in str(fdef.get("view") or ""):
                item["display"] = "email"
            spec.append(item)
    # Curated link pickers (present only when the CRM really has the link).
    for link_name, label, foreign in _ENTITY_LINK_FIELDS.get(entity, ()):
        fdef = meta_fields.get(link_name)
        if isinstance(fdef, dict) and fdef.get("type") in ("link", "linkParent"):
            item: dict[str, Any] = {
                "name": link_name + "Id", "label": label, "type": "linkselect",
                "editable": True, "linkEntity": foreign, "nameAttr": link_name + "Name",
            }
            # A company the CRM doesn't have yet can be created from the picker
            # (find-or-create — see :func:`create_company`). Only Accounts: every
            # other picker's foreign records are existing CBM people/records.
            if foreign == ACCOUNT:
                item["creatable"] = True
            spec.append(item)
    return spec


# Extra display attributes (link names etc., not in the editable field spec) read
# so the frontend can compose the view-mode summaries — e.g. the engagement's
# mentor (the id feeds the CBM Contacts card). Scalar fields (addresses, website,
# salutation) are already in the spec.
_DISPLAY_EXTRA: dict[str, tuple[str, ...]] = {
    "CEngagement": ("mentorProfileName", "mentorProfileId", "assignedUsersNames", "programName"),
}


def _select_for(spec: list[dict[str, Any]], raw: dict[str, Any], extra: tuple[str, ...] = ()) -> str:
    """Field select for a record read — the shown fields plus the ownership fields
    (only those that exist on the entity, to avoid a bad-select 400) plus any
    display-only extras that exist on the entity."""
    fields = ["id", "name"]
    if "assignedUser" in raw:
        fields.append("assignedUserId")
    if "assignedUsers" in raw:
        fields.append("assignedUsersIds")
    fields += [f["name"] for f in spec]
    fields += [f["nameAttr"] for f in spec if f.get("nameAttr")]  # link display names
    # extras: keep only those whose base link/field exists on the entity.
    for attr in extra:
        base = attr
        for suffix in ("Names", "Name", "Ids", "Id"):
            if attr.endswith(suffix):
                base = attr[: -len(suffix)]
                break
        if attr in raw or base in raw:
            fields.append(attr)
    return ",".join(dict.fromkeys(fields))


#: EspoCRM rejects a list request whose ``maxSize`` exceeds its
#: ``recordListMaxSizeLimit`` — **403 "Max size should not exceed 200"**, not a
#: truncated result. Asking for 500 in one go is why every curated link picker
#: offered nothing but "(none)": the 403 was swallowed by the best-effort
#: ``except EspoError`` and the options were simply omitted. So the options are
#: PAGED at the limit. Keep this at or below 200 unless the CRM setting is
#: raised on BOTH environments.
_OPTIONS_PAGE = 200
#: Ceiling across all pages — a picker is a dropdown, not a directory. A list
#: longer than this is logged and truncated rather than stalling the tab.
_OPTIONS_MAX = 2000


async def _link_options(client: SessionClient, entity: str) -> list[dict[str, Any]]:
    """Every ``entity`` record the USER can read, as ``{id, name}``, alphabetical.

    Paged, because one big page is refused outright (see ``_OPTIONS_PAGE``).
    """
    rows: list[dict[str, Any]] = []
    total: Optional[int] = None
    while len(rows) < _OPTIONS_MAX:
        data = await client.list(
            entity, select="name", order_by="name",
            max_size=_OPTIONS_PAGE, offset=len(rows),
        )
        page = data.get("list", [])
        if isinstance(data.get("total"), int):
            total = data["total"]
        rows.extend(page)
        if len(page) < _OPTIONS_PAGE:
            break
        if total is not None and len(rows) >= total:
            break
    # A truncated list silently hides records from the picker, and Accounts grow
    # with every intake — say so in the log rather than let it look like a
    # missing company. (Live counts 2026-08-16: 97 on prod, 93 on crm-test.)
    if total is not None and total > len(rows):
        log.warning(
            "link-picker options for %s truncated: showing %s of %s",
            entity, len(rows), total,
        )
    return [{"id": r["id"], "name": r.get("name")} for r in rows]


def _section(
    title: str, entity: str, rec: dict[str, Any], spec: list[dict[str, Any]],
    editable: bool, extra: tuple[str, ...] = (),
) -> dict[str, Any]:
    fields = []
    for f in spec:
        value = rec.get(f["name"])
        if value in (None, "", []) and not f["editable"]:
            continue  # hide empty read-only fields; keep empty editable ones
        entry = {**f, "value": value}
        if f.get("nameAttr"):  # link picker: the display name rides along
            entry["valueName"] = rec.get(f["nameAttr"])
        fields.append(entry)
    # A flat value map (all spec fields + display extras) for the summary composer.
    values = {f["name"]: rec.get(f["name"]) for f in spec}
    for f in spec:
        if f.get("nameAttr"):
            values[f["nameAttr"]] = rec.get(f["nameAttr"])
    for attr in extra:
        values[attr] = rec.get(attr)
    return {
        "title": title, "entity": entity, "id": rec.get("id"),
        "name": rec.get("name"), "editable": editable, "fields": fields, "values": values,
    }


async def _acl_edit_levels(client: SessionClient, entities: set[str]) -> dict[str, Optional[str]]:
    """The current user's ``edit`` ACL level per entity (``"no"`` / ``"own"`` /
    ``"team"`` / ``"all"`` / ``"yes"``), from their ACL table. Fails open (empty =>
    treated as permissive) if the ACL can't be read."""
    try:
        table = (await client.app_user()).get("acl", {}).get("table", {})
    except Exception:  # noqa: BLE001 — fail open; save-time 403s are handled too
        return {}
    levels: dict[str, Optional[str]] = {}
    for e in entities:
        perm = table.get(e)
        levels[e] = perm.get("edit") if isinstance(perm, dict) else perm
    return levels


def _editable_for(level: Optional[str], rec: dict[str, Any], user_id: Optional[str]) -> bool:
    """Whether the user can edit THIS record given their ``edit`` ACL level.

    ``"no"`` never; ``"own"`` only when they're the record's assigned user (so an
    unassigned record, editable by nobody but admins, reads as read-only rather
    than offering a doomed edit); everything else (``all``/``yes``/``team``/unknown)
    is treated as editable — ``team`` is left to the save to confirm."""
    if level in ("no", False):
        return False
    if level == "own":
        if not user_id:
            return False
        if rec.get("assignedUserId") == user_id:
            return True
        return user_id in (rec.get("assignedUsersIds") or [])
    return True


class _MetaCache:
    """Caches ``entityDefs.{Entity}.fields`` for the life of one request."""

    def __init__(self, client: SessionClient) -> None:
        self._client = client
        self._cache: dict[str, dict[str, Any]] = {}

    async def raw(self, entity: str) -> dict[str, Any]:
        if entity not in self._cache:
            self._cache[entity] = await self._client.metadata(f"entityDefs.{entity}.fields")
        return self._cache[entity]

    async def spec(self, entity: str) -> list[dict[str, Any]]:
        return _field_spec(await self.raw(entity), entity)


async def build_details(
    cfg: DomainConfig, client: SessionClient, parent_id: str, user_id: Optional[str] = None
) -> dict[str, Any]:
    """The Details payload.

    ``sections`` = the org records: the parent itself (``kind="parent"`` — rendered
    as the summary strip) then the company/profile cards (``kind="org"``), each with
    its editable field spec, current values, and whether THIS user can edit THIS
    record (entity ACL + per-record ownership). ``contacts`` = the client-side
    related contacts as the same section shape (rendered as one table, each row
    expandable into its edit form). ``contactSpec`` = the Contact field spec (drives
    the create-new-contact form). Mentor domain adds ``cbmContacts`` — the assigned
    mentor + co-mentors resolved through their linked Contact records.
    """
    meta = _MetaCache(client)
    parent = await client.get(cfg.parent_entity, parent_id, select=cfg.detail_select)
    await fill_company_fallback(cfg, client, [parent])
    entities = {e for _, e, _ in cfg.details_entities} | {CONTACT}
    levels = await _acl_edit_levels(client, entities)

    sections: list[dict[str, Any]] = []
    parent_values: dict[str, Any] = {}
    for title, entity, id_attr in cfg.details_entities:
        rec_id = parent_id if id_attr == "id" else parent.get(id_attr)
        if not rec_id:
            continue
        spec = await meta.spec(entity)
        extra = _DISPLAY_EXTRA.get(entity, ())
        try:
            rec = await client.get(entity, rec_id, select=_select_for(spec, await meta.raw(entity), extra))
        except EspoError as exc:
            # A card the user's role can't read must not take down the whole
            # tab (the peek pop-ups already tolerate this) — render it as a
            # "restricted" card instead. Found live 2026-07-16: staff whose
            # role lacked a read grant got "Could not load details" for the
            # entire Details tab.
            if not _is_forbidden(exc):
                raise
            sections.append({
                "title": title, "entity": entity, "id": rec_id, "name": None,
                "editable": False, "fields": [], "values": {},
                "kind": "parent" if id_attr == "id" else "org",
                "restricted": True,
            })
            continue
        editable = _editable_for(levels.get(entity), rec, user_id)
        sec = _section(title, entity, rec, spec, editable, extra)
        sec["kind"] = "parent" if id_attr == "id" else "org"
        if sec["kind"] == "parent":
            parent_values = sec["values"]
        sections.append(sec)

    # The client-side related contacts, one section each (drives the table rows
    # AND each row's expandable edit form).
    contact_spec = await meta.spec(CONTACT)
    contact_raw = await meta.raw(CONTACT)
    contacts_restricted = False
    # Through the engine (#136, task 5; CD10, CD11): the record's active
    # contacts and, apart, its former ones. With CONTACT_DETAILS off, or on a
    # CRM without the Contact Detail record type, every linked contact is
    # active and there is no former list: today's table.
    try:
        linked = await _svc_record_contacts(
            cfg, client, parent_id, select=_select_for(contact_spec, contact_raw),
            include_former=True)
    except EspoError as exc:
        if not _is_forbidden(exc):
            raise
        linked = []
        contacts_restricted = True
    contacts, former_contacts = [], []
    for c in linked:
        sec = _section(c.get("name") or "Contact", CONTACT, c, contact_spec,
                       _editable_for(levels.get(CONTACT), c, user_id))
        sec["recordStartDate"] = c.get("startDate") or ""
        if c.get("active", True):
            contacts.append(sec)
        else:
            sec["recordEndDate"] = c.get("endDate") or ""
            former_contacts.append(sec)
    former_contacts.sort(key=lambda sec: sec["recordEndDate"], reverse=True)

    # CONTACT_DETAILS (#136, task 4): where the engine is active the contact's
    # form shows the four lists, read by the form itself when it opens. Else
    # the form is today's, with task 1's list where its switch is on.
    engine_on = await contact_lists_on()
    lists_on = bool(contacts) and engine_on
    if lists_on:
        for sec in contacts:
            sec["contactDetails"] = True
    elif contacts and contact_details.enabled():
        await _add_other_emails(client, contacts)

    result: dict[str, Any] = {
        "id": parent_id, "sections": sections, "contacts": contacts,
        "contactSpec": contact_spec,
        # Which related contact is THIS record's primary — the contacts table
        # marks that row and omits "Make primary" on it.
        "primaryContactId": parent.get(cfg.primary_contact_id_attr),
    }
    if engine_on:
        # The Contacts table offers End on this record in place of Remove,
        # and lists the former contacts apart, each with its two dates.
        result["recordContacts"] = True
        result["formerContacts"] = former_contacts
        result["today"] = contact_details.today_iso()
    # Option lists for the curated link pickers (id+name of every foreign
    # record the USER can read, alphabetical). Best-effort: a forbidden or
    # failed list just omits the options — the picker renders read-only.
    link_entities = {
        f["linkEntity"]
        for sec in sections for f in sec.get("fields", ())
        if f.get("linkEntity")
    }
    if link_entities:
        options: dict[str, list[dict[str, Any]]] = {}
        for entity in sorted(link_entities):
            try:
                options[entity] = await _link_options(client, entity)
            except EspoError as exc:
                log.warning("link-picker options for %s unavailable: %s", entity, exc)
        if options:
            result["linkOptions"] = options
    if contact_details.enabled() and not lists_on:
        # The page draws each contact's "Other email addresses" list, with
        # Add, only where this is set (CONTACT_ALL_ADDRESSES, #136).
        result["allAddresses"] = True
    if contacts_restricted:
        result["contactsRestricted"] = True
    if await _svc_comanager_available(cfg, client):
        result["cbmContacts"] = await _cbm_contacts(
            cfg, client, parent_id, parent_values, contact_spec, contact_raw, levels, user_id,
        )
        # Whether an additional manager can be made THE manager from the CBM
        # Contacts card (partner / funder; never the engagement, whose mentor
        # is re-assigned in Client Administration by ruling).
        result["managerSettable"] = bool(
            cfg.parent_manager_link and cfg.parent_entity != "CEngagement"
        )
    return result


async def _add_other_emails(client: SessionClient, contacts: list[dict[str, Any]]) -> None:
    """Put ``otherEmails`` on each of the record's own contact sections: the
    addresses the contact holds besides its primary (CONTACT_ALL_ADDRESSES,
    #136). A list read never returns them, so each contact takes one single
    read, as the member. Best-effort: a contact that cannot be read gets
    ``None``, and the page says the list could not be read."""
    fulls = await asyncio.gather(
        *(contact_details.read_lists(client, c["id"]) for c in contacts),
        return_exceptions=True,
    )
    for sec, full in zip(contacts, fulls):
        if isinstance(full, BaseException):
            log.warning("details: contact %s addresses unreadable: %s", sec.get("id"), full)
            sec["otherEmails"] = None
        else:
            sec["otherEmails"] = contact_details.other_emails(full)


async def _contact_section(
    client: SessionClient, contact_id: str,
    contact_spec: list[dict[str, Any]], contact_raw: dict[str, Any],
    levels: dict[str, Optional[str]], user_id: Optional[str],
) -> Optional[dict[str, Any]]:
    """One contact as a details section; None when this user can't read it."""
    try:
        rec = await client.get(CONTACT, contact_id, select=_select_for(contact_spec, contact_raw))
    except EspoError:
        return None
    editable = _editable_for(levels.get(CONTACT), rec, user_id)
    return _section(rec.get("name") or "Contact", CONTACT, rec, contact_spec, editable)


async def _cbm_contacts(
    cfg: DomainConfig, client: SessionClient, parent_id: str, parent_values: dict[str, Any],
    contact_spec: list[dict[str, Any]], contact_raw: dict[str, Any],
    levels: dict[str, Optional[str]], user_id: Optional[str],
) -> list[dict[str, Any]]:
    """CBM-side people on the engagement, for the CBM Contacts card.

    The CRM relations (verified live 2026-07-10): the assigned mentor is
    ``CEngagement.mentorProfile`` (belongsTo CMentorProfile) and co-mentors are
    ``CEngagement.additionalMentors`` (hasMany CMentorProfile) — there is no other
    staff/person link on the engagement. Each person's phone/email lives on their
    profile's linked Contact (``CMentorProfile.contactRecord``), returned here as a
    full contact section so the row can expand into the contact edit form. Every
    read degrades gracefully (a person the user can't fully read still shows as a
    name-only row).
    """
    people: list[dict[str, Any]] = []
    seen: set[str] = set()
    # The manager link is per domain (CEngagement.mentorProfile,
    # CPartnerProfile.partnerManager, CSponsorProfile.cBMSponsorManager).
    mgr_link = cfg.parent_manager_link or "mentorProfile"
    mentor_id = parent_values.get(f"{mgr_link}Id")
    if mentor_id:
        seen.add(mentor_id)
        contact_id = None
        try:
            prof = await client.get(MENTOR_PROFILE, mentor_id, select="name,contactRecordId")
            contact_id = prof.get("contactRecordId")
        except EspoError:
            pass
        people.append({
            "profileId": mentor_id, "name": parent_values.get(f"{mgr_link}Name"),
            "role": cfg.manager_role_label, "_contactId": contact_id,
            # The row that IS the manager — the frontend puts "Make primary"
            # on every other CBM row (v0.253.0).
            "primary": True,
        })
    try:
        co = await client.list_related(
            cfg.parent_entity, parent_id, cfg.comanager_link,
            select="name,contactRecordId", max_size=200,
        )
        rows = co.get("list", [])
    except EspoError:
        rows = []
    for m in rows:
        if m["id"] in seen:
            continue
        seen.add(m["id"])
        people.append({
            "profileId": m["id"], "name": m.get("name"),
            "role": cfg.comanager_role_label, "_contactId": m.get("contactRecordId"),
        })

    out: list[dict[str, Any]] = []
    # A member's birthday is edited in My Profile alone (ruling F2).
    member_spec = [f for f in contact_spec if f["name"] not in _MEMBER_CONTACT_HIDDEN]
    for p in people:
        contact_id = p.pop("_contactId", None)
        contact = None
        if contact_id:
            contact = await _contact_section(client, contact_id, member_spec, contact_raw, levels, user_id)
        if contact and contact.get("name"):
            p["name"] = p["name"] or contact["name"]
        p["contact"] = contact
        out.append(p)
    return out


async def search_contacts(client: SessionClient, query: str) -> list[dict[str, Any]]:
    """Contact picker search for the add-existing-contact flow (name contains),
    running as the user so EspoCRM scopes the results to their ACL."""
    q = (query or "").strip()
    if len(q) < 2:
        return []
    data = await client.list(
        CONTACT,
        select="name,emailAddress,phoneNumber,accountName",
        where=[{"type": "contains", "attribute": "name", "value": q}],
        max_size=15, order_by="name",
    )
    return [
        {"id": r["id"], "name": r.get("name"), "email": r.get("emailAddress"),
         "phone": r.get("phoneNumber"), "company": r.get("accountName")}
        for r in data.get("list", [])
    ]


async def create_company(
    cfg: DomainConfig, client: SessionClient, api_client: Any,
    name: str, website: str = "", user_id: str = "",
) -> dict[str, Any]:
    """Find-or-create the company Account that the Details tab's Company picker
    will point at, and return ``{id, name, created}``.

    Creating the company and LINKING it are deliberately separate steps: this
    returns the Account, the picker selects it, and the panel's own Save writes
    the link through the same whitelisted PUT every other field uses. So one
    save covers the company alongside whatever else was edited, an abandoned
    create leaves a reusable Account rather than a half-changed record, and
    there is exactly one write path to the link.

    Reuse-by-name follows the intake orchestrators' policy
    (:func:`sessions.service._find_or_create_company`): a same-named Account is
    reused with the domain's ``cCompanyType`` merged in when missing, and the
    CREATE runs through the intake API client because the staff gate roles
    don't hold Account create.
    """
    label = (name or "").strip()
    if not label:
        raise SessionError("A company name is required.")
    url = (website or "").strip()
    if url and "://" not in url:
        url = f"https://{url}"  # Account.website is a url field
    team_ids = await _quick_add_team_ids(cfg, api_client)
    account_id, created = await _find_or_create_company(
        cfg, client, api_client, label, url, user_id=user_id or "", team_ids=team_ids,
    )
    # ``label`` is what the user typed; a reused Account may be stored with
    # different capitalisation. The save's reload re-reads the record from the
    # CRM, so the picker corrects itself immediately either way.
    return {"id": account_id, "name": label, "created": created}


async def _resolve_company_id(cfg: DomainConfig, client: SessionClient, parent_id: str) -> Optional[str]:
    """The record's company Account id: the parent's own link, or resolved
    through the client profile for legacy engagements (``fill_company_fallback``)."""
    attr = company_id_attr(cfg)
    if not attr:
        return None
    select = attr
    if cfg.company_fallback:
        select += "," + cfg.company_fallback[2]  # + the via-record id (profile)
    parent = await client.get(cfg.parent_entity, parent_id, select=select)
    await fill_company_fallback(cfg, client, [parent])
    return parent.get(attr)


async def _backfill_company(cfg: DomainConfig, client: SessionClient, parent_id: str, contact_id: str) -> None:
    """Affiliate the contact with this record's company (``Contact.account``) when
    it has none — backfill only, never overwrite an existing affiliation.
    Best-effort: the contacts-link relate is the operation that matters."""
    try:
        company_id = await _resolve_company_id(cfg, client, parent_id)
        if not company_id:
            return
        contact = await client.get(CONTACT, contact_id, select="accountId")
        if not contact.get("accountId"):
            await client.update(CONTACT, contact_id, {"accountId": company_id})
    except EspoError as exc:
        log.warning("could not backfill company on contact %s: %s", contact_id, exc)


async def _stamp_mentor_team(
    cfg: DomainConfig, client: SessionClient, parent_id: str, contact_id: str
) -> None:
    """Merge the engagement's mentor team (assigned mentor + co-mentors) into a
    newly-attached contact's ``assignedUsers`` — stamp-drift layer 2
    (2026-07-20): a contact added AFTER assignment was otherwise born
    unstamped, so the mentors' own-scope roles couldn't touch it (the
    session-attendee 403 class). Mentor domain only; best-effort — a stamp
    failure never fails the link (the nightly reconciliation is the backstop).
    Merge-only: existing assigned users are always kept."""
    if not cfg.supports_comentor or cfg.parent_entity != "CEngagement":
        return  # the engagement's read-own machinery; partner / funder roles read at team
    try:
        from .service import _engagement_mentor_user_ids

        team = await _engagement_mentor_user_ids(cfg, client, parent_id)
        if not team:
            return  # unassigned engagement — the Assign re-homing stamps later
        rec = await client.get(CONTACT, contact_id, select="assignedUsersIds")
        current = list(rec.get("assignedUsersIds") or [])
        add = [u for u in team if u not in current]
        if not add:
            return
        await client.update(CONTACT, contact_id, {"assignedUsersIds": current + add})
        log.info(
            "stamped mentor team onto Contact/%s (+%d user(s), engagement %s)",
            contact_id, len(add), parent_id,
        )
    except EspoError as exc:
        log.warning(
            "mentor-team stamp failed for Contact/%s (engagement %s) — the "
            "nightly reconciliation will correct it: %s",
            contact_id, parent_id, exc,
        )


def _refuse_cbm_member(contact: dict[str, Any]) -> None:
    """Raise when the contact is a CBM member: members belong on the CBM
    contacts card, never as a record contact. Attached as one, a member's
    Contact used to gain the client's company (production, 11-06-26)."""
    if is_member_contact(contact.get("cContactType")):
        raise SessionError(
            f"{contact.get('name') or 'This person'} is a {abbr()} member. "
            f"Add them on the {abbr()} contacts card instead."
        )


async def link_contact(cfg: DomainConfig, client: SessionClient, parent_id: str, contact_id: str) -> None:
    """Attach an EXISTING contact to this record via the domain's contacts link
    (``CEngagement.engagementContacts`` / ``CPartnerProfile.contacts`` /
    ``CSponsorProfile.sponsorContacts`` — the relation the Details tab lists), then
    backfill its company affiliation (see :func:`_backfill_company`) and stamp
    the mentor team onto it (see :func:`_stamp_mentor_team`). A CBM member is
    refused before anything is written (see :func:`_refuse_cbm_member`)."""
    contact = await client.get(CONTACT, contact_id, select="name,cContactType")
    _refuse_cbm_member(contact)
    await _attach_contact(cfg, client, parent_id, contact_id)


async def _attach_contact(cfg: DomainConfig, client: SessionClient, parent_id: str, contact_id: str) -> None:
    """The writes of :func:`link_contact`, for a contact already checked."""
    await client.relate(cfg.parent_entity, parent_id, cfg.parent_contacts_link, contact_id)
    await _start_entry(cfg, parent_id, contact_id)
    await _backfill_company(cfg, client, parent_id, contact_id)
    await _stamp_mentor_team(cfg, client, parent_id, contact_id)


async def _start_entry(cfg: DomainConfig, parent_id: str, contact_id: str) -> None:
    """A contact just linked to a record starts there today (#136, CD10): a
    former contact added again is active again, and a new one has its start
    date. Best-effort, after the link (the operation that matters): with the
    switch off nothing is written, a contact already active is left as they
    are, and a failure is logged (the nightly check adopts the link)."""
    try:
        system = detail_system()
        if not await contact_details.active(system):
            return
        await contact_details.start_on_record(system, cfg.parent_entity, parent_id, contact_id)
    except contact_details.ContactDetailError:
        return      # already an active contact of this record
    except Exception as exc:  # noqa: BLE001 — never fails the link
        log.warning("could not start Contact/%s on %s/%s: %s; the nightly check adopts it",
                    contact_id, cfg.parent_entity, parent_id, exc)


async def unlink_contact(cfg: DomainConfig, client: SessionClient, parent_id: str, contact_id: str) -> None:
    """Detach a contact from this record — the reverse of :func:`link_contact`.
    Removes the relation only: the Contact record itself (and any company
    affiliation the link flow backfilled) is never touched."""
    await client.unrelate(cfg.parent_entity, parent_id, cfg.parent_contacts_link, contact_id)


#: Never null-filled onto a matched contact: the match key, the company link
#: (backfilled by :func:`link_contact` instead) and the type discriminator.
_MATCH_NO_FILL = frozenset({"emailAddress", "accountId", "cContactType"})


async def _matched_contact(
    match_client: Any, email: str, keys: list[str]
) -> Optional[dict[str, Any]]:
    """The Contact already holding ``email``, read with ``keys`` for the
    null-fill, or None."""
    select = ",".join(dict.fromkeys(["id", "name", "cContactType", *keys]))
    data = await match_client.list(
        CONTACT,
        where=[{"type": "equals", "attribute": "emailAddress", "value": email}],
        select=select, max_size=1,
    )
    rows = data.get("list") or []
    return rows[0] if rows else None


async def create_contact(
    cfg: DomainConfig, client: SessionClient, parent_id: str, changes: dict[str, Any],
    *, match_client: Any = None, company_id: Optional[str] = None,
) -> dict[str, Any]:
    """Create a NEW contact and link it to this record in one operation.

    ``company_id`` is a company the person chose for the contact (the email
    composer's row); it wins over the record's own company (Doug's ruling
    10-30-26, option A). It used to ride in ``changes`` as ``accountId``,
    where the field whitelist dropped it and the record's company was
    stamped instead.

    The payload is whitelisted against the live Contact field spec (drifted enum
    values dropped — same policy as saves) and the company affiliation
    (``accountId``) is stamped from this record's Account. Create → relate,
    halt-on-failure: a relate failure surfaces as an error (the created id is in
    the message so nothing is silently lost).

    **This screen is a door** (Doug's ruling 10-18-26), so it follows the
    doors' contact rule: a contact whose email the CRM already holds is
    REUSED — linked to this record, its empty fields null-filled, nothing
    overwritten — never created a second time. The match reads through
    ``match_client`` (the intake API client from the router), because a
    user whose role reads contacts at *own* or *team* cannot see the
    existing one and would otherwise create a duplicate (the v0.249.1
    lesson). A CBM member's contact is refused: members are added on the
    CBM contacts card, never as a record contact."""
    meta_fields = await client.metadata(f"entityDefs.{CONTACT}.fields")
    spec = {f["name"]: f for f in _field_spec(meta_fields, CONTACT)}
    payload = _clean_changes(spec, changes)
    if not (payload.get("lastName") or payload.get("firstName")):
        raise SessionError("A first or last name is required to create a contact.")
    email = str(payload.get("emailAddress") or "").strip()
    if email:
        fill_keys = [k for k in payload if k not in _MATCH_NO_FILL]
        existing = await _matched_contact(match_client or client, email, fill_keys)
        if existing:
            return await _reuse_contact(cfg, client, parent_id, existing, payload, fill_keys)
    if company_id:
        payload["accountId"] = company_id
    else:
        try:
            record_company = await _resolve_company_id(cfg, client, parent_id)
            if record_company:
                payload.setdefault("accountId", record_company)
        except EspoError as exc:
            log.warning("could not read company for new contact on %s: %s", parent_id, exc)
    created = await client.create(CONTACT, payload)
    try:
        await client.relate(cfg.parent_entity, parent_id, cfg.parent_contacts_link, created["id"])
    except EspoError as exc:
        raise EspoError(
            f"The contact was created (id {created['id']}) but could not be linked "
            f"to this record: {exc}"
        ) from exc
    await _start_entry(cfg, parent_id, created["id"])
    await _stamp_mentor_team(cfg, client, parent_id, created["id"])
    return {"id": created["id"]}


async def _reuse_contact(
    cfg: DomainConfig, client: SessionClient, parent_id: str,
    existing: dict[str, Any], payload: dict[str, Any], fill_keys: list[str],
) -> dict[str, Any]:
    """Link a matched contact and null-fill its empty fields (see
    :func:`create_contact`). The null-fill runs as the user and is
    best-effort: a role that cannot edit the contact still gets it linked."""
    _refuse_cbm_member(existing)
    fill ={k: payload[k] for k in fill_keys
            if payload.get(k) not in (None, "", []) and existing.get(k) in (None, "", [])}
    if fill:
        try:
            await client.update(CONTACT, existing["id"], fill)
        except EspoError as exc:
            log.warning("could not null-fill matched contact %s: %s", existing["id"], exc)
            fill = {}
    await _attach_contact(cfg, client, parent_id, existing["id"])
    return {"id": existing["id"], "matched": True, "name": existing.get("name"),
            "filled": sorted(fill)}


def _clean_changes(spec: dict[str, dict[str, Any]], changes: dict[str, Any]) -> dict[str, Any]:
    """Whitelist a change set against an entity's editable field spec, dropping
    enum/multiEnum values outside the live options so one drifted value can't 400
    the whole write (non-required-enum policy). Phone-type fields are normalized
    to E.164 — the only format EspoCRM accepts."""
    payload: dict[str, Any] = {}
    for name, value in changes.items():
        f = spec.get(name)
        if not f or not f.get("editable"):
            continue  # not an editable field on this entity — drop
        opts = f.get("options")
        if opts is not None and f["type"] == "enum":
            if value not in (None, "") and value not in opts:
                continue  # drifted single enum — omit (keeps stored value)
        elif opts is not None and f["type"] == "multiEnum" and isinstance(value, list):
            value = [v for v in value if v in opts]
        if f.get("phone") and isinstance(value, str) and value.strip():
            value = to_e164(value)
        if f["type"] == "linkselect" and value == "":
            value = None  # "" from the select's blank option = clear the link
        payload[name] = value
    return payload


def _and(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _kept(ftype: str, sent: Any, stored: Any) -> bool:
    """Whether the CRM holds what was sent, compared as a reader would."""
    if ftype == "bool":
        return bool(sent) == bool(stored)
    if ftype == "date":
        return str(sent or "")[:10] == str(stored or "")[:10]
    return (sent or "") == (stored or "")


async def _read_back(
    client: SessionClient, entity: str, record_id: str,
    spec: dict[str, dict[str, Any]], payload: dict[str, Any],
) -> Optional[dict[str, Any]]:
    """The stored values of the written fields that read back exactly
    (``_READ_BACK_TYPES``), or None when there is none or the read fails.
    Best-effort: it never fails a save."""
    names = [n for n in payload if spec.get(n, {}).get("type") in _READ_BACK_TYPES]
    if not names:
        return None
    try:
        rec = await client.get(entity, record_id, select=",".join(names))
    except Exception as exc:  # noqa: BLE001 — never fails the save
        log.warning("details: read-back of %s/%s failed: %s", entity, record_id, exc)
        return None
    return {n: rec.get(n) for n in names}


def _dropped_by_crm(
    spec: dict[str, dict[str, Any]], payload: dict[str, Any],
    before: Optional[dict[str, Any]], after: Optional[dict[str, Any]],
) -> list[str]:
    """The written fields the CRM did not keep. A role's field rule drops a
    write with HTTP 200 (the Mentor Role's rules on Contact, for one), so the
    save reads the fields before and after its write: a field is named when
    the CRM still holds exactly what it held before, and that is not what was
    sent. A value the CRM changed to something else (a formula, say) is not a
    dropped write and is not named."""
    if before is None or after is None:
        return []
    out = []
    for n in after:
        t = spec[n]["type"]
        if not _kept(t, payload[n], after[n]) and _kept(t, before.get(n), after[n]):
            out.append(n)
    return out


async def save_details(
    client: SessionClient, entity: str, record_id: str, changes: dict[str, Any]
) -> dict[str, Any]:
    """Save whitelisted changes to one entity (see :func:`_clean_changes`)."""
    meta_fields = await client.metadata(f"entityDefs.{entity}.fields")
    spec = {f["name"]: f for f in _field_spec(meta_fields, entity)}
    payload = _clean_changes(spec, changes)
    for name, message in _NOT_AFTER_TODAY.get(entity, {}).items():
        value = payload.get(name)
        if isinstance(value, str) and value[:10] > _latest_today():
            raise SessionError(message)  # before any write
    dropped: list[str] = []
    if payload:
        before = await _read_back(client, entity, record_id, spec, payload)
        # CONTACT_ALL_ADDRESSES (#136): a changed email or phone of a contact
        # is sent with the contact's full list, so the old value is kept as a
        # further value. Off, or for any other record, the payload goes as is.
        to_send = (await contact_details.with_kept_values(client, record_id, payload)
                   if entity == CONTACT else payload)
        await client.update(entity, record_id, to_send)
        after = await _read_back(client, entity, record_id, spec, payload) if before is not None else None
        dropped = _dropped_by_crm(spec, payload, before, after)
    result: dict[str, Any] = {"entity": entity, "id": record_id,
                              "saved": [n for n in payload if n not in dropped]}
    if dropped:
        labels = [spec[n]["label"] for n in dropped]
        result["dropped"] = [{"name": n, "label": spec[n]["label"]} for n in dropped]
        result["warning"] = (
            "The CRM did not keep " + _and(labels) + ". Your role may not be allowed to "
            f"change {'it' if len(labels) == 1 else 'them'}. Ask {abbr()} staff to check "
            "your role's field rules. Everything else was saved.")
        log.warning("details: %s/%s kept nothing for %s (a field rule on the role?)",
                    entity, record_id, ", ".join(dropped))
    if entity == engagement_close.ENGAGEMENT and "engagementStatus" in payload:
        # Ruling 70: a closing engagement gains its close date (a date typed
        # in the same save wins).
        closed_on = await engagement_close.stamp_close_date(
            client, record_id, payload.get("engagementStatus"), payload=payload)
        if closed_on:
            result["closeDate"] = closed_on
    return result


async def is_editable_wysiwyg(client: SessionClient, entity: str, field: str) -> bool:
    """Whether ``entity.field`` is an EDITABLE WYSIWYG field per live metadata —
    the gate for inline-image uploads targeting a Details-tab field. Only a
    wysiwyg field may hold an inline attachment: EspoCRM's Wysiwyg saver is
    what binds the attachment to the record on save, so an image referenced
    from any other field type would be collected by cleanup later."""
    meta_fields = await client.metadata(f"entityDefs.{entity}.fields")
    spec = {f["name"]: f for f in _field_spec(meta_fields, entity)}
    f = spec.get(field)
    return bool(f and f.get("editable") and f["type"] == "wysiwyg")


# =====================================================================================
# A contact's details as four lists (#136, task 4; rulings CD1, CD3, CD5, CD7)
# =====================================================================================
# The contact's form in Client, Partner and Funder Management shows a
# contact's emails, phones, postal addresses and companies as four lists, each
# entry with its label and dates, ended entries apart. Every action goes
# through the engine, ``core/contact_details.py``; nothing here writes a
# Contact or a Contact Detail record itself. One code path for the three
# applications: nothing below reads the domain.

#: The four lists, in the order the form shows them: the engine's kind, the
#: list's title, and the words for one entry ("an email address").
DETAIL_LISTS: tuple[tuple[str, str, str], ...] = (
    (contact_details.KIND_EMAIL, "Emails", "an email address"),
    (contact_details.KIND_PHONE, "Phones", "a phone number"),
    (contact_details.KIND_ADDRESS, "Postal addresses", "a postal address"),
    (contact_details.KIND_COMPANY, "Companies", "a company"),
)
#: The labels offered per kind (ruling CD1: a label is a reminder for people,
#: nothing acts on it). Drafted by the plan, Doug's to change. "Other" lets
#: the member type a label of their own. A phone's label is the CRM's own
#: kind of number where the CRM can be asked (``detail_labels``). A company
#: has no label: the title serves.
DETAIL_LABELS: dict[str, tuple[str, ...]] = {
    contact_details.KIND_EMAIL: ("Work", "Personal", "Sends from", "Other"),
    contact_details.KIND_PHONE: ("Mobile", "Office", "Home", "Fax", "Other"),
    contact_details.KIND_ADDRESS: ("Home", "Work", "Mailing", "Seasonal", "Other"),
    contact_details.KIND_COMPANY: (),
}
_DETAIL_NOUN = {kind: noun for kind, _title, noun in DETAIL_LISTS}

# The action log's words for the six actions (``actionType`` is free text).
ACT_DETAIL_ADDED = "Contact Detail Added"
ACT_DETAIL_CORRECTED = "Contact Detail Corrected"
ACT_DETAIL_REPLACED = "Contact Detail Replaced"
ACT_DETAIL_ENDED = "Contact Detail Ended"
ACT_DETAIL_PRIMARY = "Contact Detail Made Primary"
ACT_DETAIL_REMOVED = "Contact Detail Removed"
#: action -> (the action log's word, the summary's verb)
DETAIL_ACTIONS: dict[str, tuple[str, str]] = {
    "add": (ACT_DETAIL_ADDED, "Added"),
    "correct": (ACT_DETAIL_CORRECTED, "Corrected"),
    "replace": (ACT_DETAIL_REPLACED, "Replaced"),
    "end": (ACT_DETAIL_ENDED, "Ended"),
    "primary": (ACT_DETAIL_PRIMARY, "Made primary"),
    "remove": (ACT_DETAIL_REMOVED, "Removed"),
}
#: What a member who is not a staff administrator reads on Remove (CD7).
REMOVE_REFUSED = ("Only a staff administrator can remove an entry. "
                  "Use End for a value that is no longer used.")


def detail_system() -> Any:
    """The organisation-wide key's client, which reads and writes Contact
    Detail (None in dry-run mode). Its own function so a test and a local
    copy can put a CRM kept in memory in its place."""
    return contact_details.system_client()


async def contact_lists_on(system: Any = None) -> bool:
    """Whether the contact's form shows the four lists: ``CONTACT_DETAILS``
    is on and this CRM has the Contact Detail record type. Never raises."""
    try:
        return await contact_details.active(system if system is not None else detail_system())
    except Exception as exc:  # noqa: BLE001 — the form falls back to today's
        log.warning("details: contact details unavailable: %s", exc)
        return False


async def detail_labels(client: SessionClient) -> dict[str, list[str]]:
    """The labels offered per kind. A phone's are the CRM's own kinds of
    number, so a chosen label is always copied to the built-in kind."""
    labels = {kind: list(values) for kind, values in DETAIL_LABELS.items()}
    kinds = await contact_details.phone_types(client)
    if kinds:
        labels[contact_details.KIND_PHONE] = kinds + (["Other"] if "Other" not in kinds else [])
    return labels


def _detail_row(entry: dict[str, Any], marks: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """One entry as the form shows it."""
    kind = entry["kind"]
    address = entry.get("address") or {}
    row = {
        "id": entry["id"], "kind": kind, "value": entry.get("value") or "",
        "address": address, "companyId": entry.get("companyId") or "",
        "companyName": entry.get("companyName") or "", "title": entry.get("title") or "",
        "label": entry.get("label") or "", "primary": bool(entry.get("primary")) and entry["current"],
        "startDate": entry.get("startDate") or "", "endDate": entry.get("endDate") or "",
        "note": entry.get("note") or "", "current": entry["current"],
        # What the entry is, in words, for a pop-up's sentence.
        "text": contact_details.describe({**entry, "label": "", "title": ""}) or "",
    }
    if kind == contact_details.KIND_EMAIL and entry["current"]:
        mark = marks.get(contact_details.email_key(entry.get("value"))) or {}
        row["optOut"], row["invalid"] = bool(mark.get("optOut")), bool(mark.get("invalid"))
    return row


async def contact_lists(client: SessionClient, system: Any, contact_id: str, *,
                        is_admin: bool = False) -> dict[str, Any]:
    """A contact's four lists. The member's own read of the Contact is the
    gate (the engine makes it first). ``available`` is False where the
    switch is off or the CRM has no Contact Detail: the form is then
    today's."""
    data = await contact_details.read(client, system, contact_id)
    contact = data["contact"]
    if data["source"] != "entries":
        return {"contactId": contact_id, "name": contact.get("name") or "", "available": False}
    marks = {e["value"]: e for e in contact_details.builtin_emails(contact)}
    labels = await detail_labels(client)
    lists = []
    for kind, title, noun in DETAIL_LISTS:
        mine = [e for e in data["entries"] if e["kind"] == kind]
        current = sorted((e for e in mine if e["current"]),
                         key=lambda e: (not e["primary"], e["startDate"] or "", e["createdAt"]))
        ended = sorted((e for e in mine if not e["current"]),
                       key=lambda e: (e["endDate"], e["createdAt"]), reverse=True)
        lists.append({
            "kind": kind, "title": title, "noun": noun, "labels": labels.get(kind, []),
            "current": [_detail_row(e, marks) for e in current],
            "ended": [_detail_row(e, marks) for e in ended],
        })
    return {"contactId": contact_id, "name": contact.get("name") or "", "available": True,
            "canRemove": bool(is_admin), "today": contact_details.today_iso(),
            "labelMax": contact_details.LABEL_MAX, "titleMax": contact_details.TITLE_MAX,
            "lists": lists}


async def _detail_company(client: SessionClient, api_client: Any, body: dict[str, Any]) -> dict[str, Any]:
    """The company of a company entry: one the member picked, read as the
    member (the gate), or a name confirmed as new, found or created by the
    composer's own rule (``comms.service.resolve_company``: a same-named
    company is reused, never made twice)."""
    from comms import service as comms_service

    new_name = " ".join(str(body.get("newCompanyName") or "").split())
    company_id = str(body.get("companyId") or "").strip()
    if not company_id and new_name:
        company_id = await comms_service.resolve_company(client, api_client, new_name) or ""
    if not company_id:
        raise contact_details.ContactDetailError("Choose a company.")
    company = await client.get(ACCOUNT, company_id, select="name")
    return {"company_id": company_id, "company_name": (company or {}).get("name") or new_name}


async def _detail_entered(client: SessionClient, api_client: Any, kind: str,
                          body: dict[str, Any]) -> dict[str, Any]:
    """What the member entered for one entry, as the engine's arguments."""
    entered: dict[str, Any] = {"note": str(body.get("note") or "")}
    if kind in (contact_details.KIND_EMAIL, contact_details.KIND_PHONE):
        entered.update(value=str(body.get("value") or ""), label=str(body.get("label") or ""))
    elif kind == contact_details.KIND_ADDRESS:
        address = body.get("address") if isinstance(body.get("address"), dict) else {}
        entered.update(address={p: str(address.get(p) or "") for p in contact_details.ADDRESS_PARTS},
                       label=str(body.get("label") or ""))
    elif kind == contact_details.KIND_COMPANY:
        entered.update(await _detail_company(client, api_client, body), title=str(body.get("title") or ""))
    else:
        raise contact_details.ContactDetailError("Choose what to add: an email, a phone, a postal address or a company.")
    return entered


async def _detail_kind(system: Any, contact_id: str, entry_id: str) -> str:
    """The kind of an existing entry of this contact (in words when it is gone)."""
    entries = (await contact_details.entries_for(system, [contact_id])).get(contact_id, [])
    entry = next((e for e in entries if e["id"] == entry_id), None)
    if entry is None or entry["kind"] not in _DETAIL_NOUN:
        raise contact_details.ContactDetailError("That entry is no longer there. Reload the contact and try again.")
    return entry["kind"]


async def contact_list_action(
    client: SessionClient, system: Any, api_client: Any, contact_id: str, action: str, *,
    entry_id: str = "", body: Optional[dict[str, Any]] = None, is_admin: bool = False,
    user_id: str = "",
) -> dict[str, Any]:
    """Run one of the six actions through the engine and return what the
    router records and the form redraws: ``fields`` (old and new values as
    ``{"from", "to"}``), ``kind``, ``warning`` and the fresh ``lists``.

    Ending a company (task 5) may name, in ``endRecords``, that company's
    records on which the person is to become a former contact as well; what
    was done there comes back as ``recordsEnded`` and ``recordsLeft``.

    Raises ``contact_details.ContactDetailError`` in words a member can read
    (a refused entry, Remove by a member who is not a staff administrator,
    the feature not switched on) and ``EspoError`` where the CRM refuses."""
    body = body or {}
    if action == "remove" and not is_admin:
        raise contact_details.ContactDetailError(REMOVE_REFUSED)    # before anything is read
    if not await contact_details.active(system):
        raise contact_details.ContactDetailsUnavailable(
            "Contact details with a history are not switched on here.")
    if action == "add":
        kind = str(body.get("kind") or "")
        entered = await _detail_entered(client, api_client, kind, body)
        result = await contact_details.add(client, system, contact_id, kind,
                                           primary=bool(body.get("primary")),
                                           start_date=body.get("startDate") or None,
                                           member_dates=bool(body.get("startDate")),
                                           **entered)
    elif action in ("correct", "replace"):
        kind = await _detail_kind(system, contact_id, entry_id)
        entered = await _detail_entered(client, api_client, kind, body)
        if action == "correct":
            # A date not sent stays as it is; an empty start date means "not known".
            dates = {name: body[key] for name, key in (("start_date", "startDate"), ("end_date", "endDate"))
                     if body.get(key) is not None}
            result = await contact_details.correct(client, system, contact_id, entry_id, **dates, **entered)
        else:
            result = await contact_details.replace(
                client, system, contact_id, entry_id, start_date=body.get("startDate") or None,
                end_date=body.get("endDate") or None, **entered)
    elif action == "end":
        result = await contact_details.end(client, system, contact_id, entry_id,
                                           end_date=body.get("endDate") or None,
                                           member_dates=bool(body.get("endDate")),
                                           new_primary_id=str(body.get("newPrimaryId") or "") or None)
    elif action == "primary":
        result = await contact_details.make_primary(client, system, contact_id, entry_id)
    elif action == "remove":
        result = await contact_details.remove(client, system, contact_id, entry_id, is_admin=is_admin)
    else:
        raise contact_details.ContactDetailError("That action is not one of the contact details actions.")
    more: dict[str, Any] = {}
    warning = result.get("warning")
    ended = result.get("entry") or {}
    if (action == "end" and result["kind"] == contact_details.KIND_COMPANY
            and body.get("endRecords") and ended.get("companyId")):
        more = await end_company_records(
            client, system, contact_id, ended["companyId"], list(body["endRecords"]),
            end_date=ended.get("endDate") or None, user_id=user_id, is_admin=is_admin)
        if more["recordsLeft"]:
            left = "\n".join(f"{r['name']}: {r['reason']}" for r in more["recordsLeft"])
            warning = "\n\n".join(filter(None, [
                warning, "The company was ended. These records were left as they are:\n" + left]))
    view = await contact_lists(client, system, contact_id, is_admin=is_admin)
    return {**view, **more, "status": "ok", "action": action, "kind": result["kind"],
            "fields": result.get("fields") or {}, "warning": warning}


def detail_summary(action: str, kind: str, name: str) -> str:
    """The action log's one line: what was done, never the value itself."""
    verb = DETAIL_ACTIONS[action][1]
    noun = _DETAIL_NOUN.get(kind, "an entry")
    who = name or "a contact"
    if action == "primary":
        return f"Made {noun} the primary one of {who}."
    if action == "add":
        return f"Added {noun} to {who}."
    if action == "remove":
        return f"Removed {noun} from {who}."
    return f"{verb} {noun} of {who}."


async def search_companies(client: SessionClient, query: str) -> list[dict[str, Any]]:
    """The companies the member can read whose name contains ``query``, for
    the company picker of a company entry (the composer's own search)."""
    from comms import service as comms_service

    q = (query or "").strip()
    if not q:
        return []
    return await comms_service.search_companies(client, q)


# =====================================================================================
# A record's contacts have a history (#136, task 5; rulings CD10, CD11, CD12)
# =====================================================================================
# A contact's place on a partner, funder or client engagement is never
# removed. *End on this record* makes them a former contact, with the date;
# a former contact can be made active again, which starts a new entry. The
# record's own link stays: nothing here unrelates. One code path for the
# three applications, keyed by ``DomainConfig``.
#
# **The gate.** Ending and starting write Contact Detail under the
# organisation-wide key, so the CRM itself checks nothing of the member. The
# member's own read of the record comes first, then the member's right to
# edit that record, read from their own access table (the verdict the page
# shows on the record's Edit buttons). Remove used to be an unrelate as the
# member, which the CRM refused without edit on the record: the same right.

ACT_RECORD_CONTACT_ENDED = "Record Contact Ended"
ACT_RECORD_CONTACT_STARTED = "Record Contact Made Active"
#: What the member reads where they may not change a record's contacts.
RECORD_REFUSED = "You do not have permission to change this record's contacts. Ask {{abbr}} staff if you need it."
RECORD_GONE = "This record does not exist or you do not have access to it."
PRIMARY_NEEDED = "Choose who becomes the primary contact."


class RecordContactRefused(SessionError):
    """The member may not change this record's contacts (the router answers 403)."""


def _refused() -> RecordContactRefused:
    from core.branding import render_text

    return RecordContactRefused(render_text(RECORD_REFUSED))


async def _may_edit_record(client: SessionClient, entity: str, record_id: str, *,
                           user_id: str, is_admin: bool = False) -> dict[str, Any]:
    """The record, read as the member, when the member may edit it; else
    :class:`RecordContactRefused`. ``no`` never; ``own`` when they are an
    assigned user; ``team`` when they are an assigned user or share one of
    the record's teams; anything else (``all``, ``yes``) yes. A sign-in whose
    rights cannot be read is refused: this gate has no save behind it that
    the CRM would refuse."""
    raw = await client.metadata(f"entityDefs.{entity}.fields") or {}
    select = ["id", "name"]
    for field, attr in (("assignedUser", "assignedUserId"), ("assignedUsers", "assignedUsersIds"),
                        ("teams", "teamsIds")):
        if field in raw:
            select.append(attr)
    record = await client.get(entity, record_id, select=",".join(select))     # the member's read
    if is_admin:
        return record
    try:
        who = await client.app_user()
    except Exception as exc:  # noqa: BLE001 — unreadable rights are no rights here
        log.warning("record contacts: rights of %s unreadable: %s", user_id, exc)
        raise _refused() from exc
    perm = ((who or {}).get("acl") or {}).get("table", {}).get(entity)
    level = perm.get("edit") if isinstance(perm, dict) else perm
    if level == "team":
        mine = set(((who or {}).get("user") or {}).get("teamsIds") or [])
        if mine & set(record.get("teamsIds") or []) or _editable_for("own", record, user_id):
            return record
        raise _refused()
    if not _editable_for(level, record, user_id):
        raise _refused()
    return record


async def _on_record(cfg: DomainConfig, client: SessionClient, parent_id: str,
                     contact_id: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The contact as the record holds them, and every contact of the record
    (the member's own read of the record's contacts, through the engine)."""
    everyone = await _svc_record_contacts(cfg, client, parent_id, select="name", include_former=True)
    row = next((c for c in everyone if c.get("id") == contact_id), None)
    if row is None:
        raise SessionError("That person is not a contact of this record.")
    return row, everyone


async def end_record_contact(
    cfg: DomainConfig, client: SessionClient, system: Any, parent_id: str, contact_id: str, *,
    user_id: str, is_admin: bool = False, end_date: Optional[str] = None,
    new_primary_id: str = "", actor: Optional[str] = None,
) -> dict[str, Any]:
    """*End on this record*: the contact becomes a former contact, with the
    date the member gave (today when none). **Nobody is unlinked.**

    Where the contact is the record's primary contact and the application
    can change the primary (partner, funder) and another active contact
    exists, ``new_primary_id`` names who takes over; it is written first, as
    the member, so a refusal there ends nobody. Otherwise the record keeps
    naming its primary contact (``primaryKept``); nothing is sent to them
    while they are a former contact."""
    record = await _may_edit_record(client, cfg.parent_entity, parent_id,
                                    user_id=user_id, is_admin=is_admin)
    row, everyone = await _on_record(cfg, client, parent_id, contact_id)
    if not row.get("active", True):
        raise contact_details.ContactDetailError("This person is already a former contact of this record.")
    if end_date:        # a date the engine will refuse is refused before the primary is touched
        contact_details.check_dates(row.get("startDate") or None, end_date)
    parent = await client.get(cfg.parent_entity, parent_id, select=cfg.primary_contact_id_attr)
    is_primary = parent.get(cfg.primary_contact_id_attr) == contact_id
    others = [c for c in everyone if c.get("active", True) and c.get("id") != contact_id]
    primary: dict[str, Any] = {}
    if is_primary and cfg.primary_contact_settable and others:
        if not new_primary_id or not any(c["id"] == new_primary_id for c in others):
            raise SessionError(PRIMARY_NEEDED)
        from .service import set_primary_contact

        primary = await set_primary_contact(cfg, client, parent_id, new_primary_id, actor=actor)
    done = await contact_details.end_on_record(
        system, cfg.parent_entity, parent_id, contact_id,
        contact_name=row.get("name") or "", record_name=record.get("name") or "",
        end_date=end_date or None, member_dates=bool(end_date))
    fields = dict(done["fields"])
    if primary.get("changed"):
        fields["Primary contact"] = {"from": row.get("name") or None, "to": primary.get("contactName")}
    return {"status": "ok", "contactId": contact_id, "contactName": row.get("name") or "",
            "recordName": record.get("name") or "", "endDate": done["endDate"], "fields": fields,
            "newPrimaryName": primary.get("contactName") if primary.get("changed") else None,
            "primaryKept": bool(is_primary and not primary.get("changed"))}


async def start_record_contact(
    cfg: DomainConfig, client: SessionClient, system: Any, parent_id: str, contact_id: str, *,
    user_id: str, is_admin: bool = False, start_date: Optional[str] = None,
) -> dict[str, Any]:
    """A former contact is made active again: a new entry starts, on the
    date the member gave (today when none). The earlier entry stays, with
    its two dates."""
    record = await _may_edit_record(client, cfg.parent_entity, parent_id,
                                    user_id=user_id, is_admin=is_admin)
    row, _everyone = await _on_record(cfg, client, parent_id, contact_id)
    if row.get("active", True):
        raise contact_details.ContactDetailError("This person is already an active contact of this record.")
    done = await contact_details.start_on_record(
        system, cfg.parent_entity, parent_id, contact_id,
        contact_name=row.get("name") or "", record_name=record.get("name") or "",
        start_date=start_date or None, member_dates=bool(start_date))
    return {"status": "ok", "contactId": contact_id, "contactName": row.get("name") or "",
            "recordName": record.get("name") or "", "startDate": done["startDate"],
            "fields": done["fields"]}


def record_contact_summary(ended: bool, name: str, when: str) -> str:
    """The action log's one line."""
    who = name or "A contact"
    return (f"{who} became a former contact, ended {when}." if ended
            else f"{who} was made an active contact again, started {when}.")


# --- ending a company asks about that company's records ---------------------------------

def _record_domains() -> dict[str, DomainConfig]:
    from .config import DOMAINS

    return {d.parent_entity: d for d in DOMAINS.values()}


async def company_records(
    client: SessionClient, system: Any, contact_id: str, company_id: str, *,
    user_id: str, is_admin: bool = False,
) -> dict[str, Any]:
    """The records of one company on which a contact is an ACTIVE contact:
    what the End pop-up of a company entry lists, each with a tick.

    ``records``: ``{key, recordType, recordId, name, where, canEnd, reason}``
    for each record the member can read; one the member may not change has
    ``canEnd`` False and the reason. ``hidden`` counts the records the
    member cannot read at all, which are never named. The contact's records
    come from the contact's own entries; each record's company is read under
    the organisation-wide key; the verdict is the member's own."""
    out: dict[str, Any] = {"records": [], "hidden": 0}
    if not company_id:
        return out
    domains = _record_domains()
    for item in await contact_details.contact_records(system, contact_id):
        cfg = domains.get(item["recordType"])
        if cfg is None:
            continue
        try:
            if await _resolve_company_id(cfg, system, item["recordId"]) != company_id:
                continue
        except EspoError as exc:
            log.warning("company records: company of %s/%s unreadable: %s",
                        item["recordType"], item["recordId"], exc)
            continue
        row = {"key": f"{item['recordType']}:{item['recordId']}", "recordType": item["recordType"],
               "recordId": item["recordId"], "name": item["recordName"], "where": cfg.title,
               "startDate": item["startDate"], "canEnd": True, "reason": ""}
        try:
            record = await _may_edit_record(client, item["recordType"], item["recordId"],
                                            user_id=user_id, is_admin=is_admin)
            row["name"] = record.get("name") or row["name"]
        except RecordContactRefused:
            row.update(canEnd=False, reason="You do not have permission to change this record's contacts.")
        except EspoError:
            out["hidden"] += 1          # a record the member cannot read is never named
            continue
        out["records"].append(row)
    out["records"].sort(key=lambda r: (r["where"], r["name"] or ""))
    return out


async def company_records_for_entry(
    client: SessionClient, system: Any, contact_id: str, entry_id: str, *,
    user_id: str, is_admin: bool = False,
) -> dict[str, Any]:
    """:func:`company_records` for a company entry of the contact. The
    member's own read of the Contact comes first and is the gate."""
    data = await contact_details.read(client, system, contact_id)
    entry = next((e for e in data["entries"] if e.get("id") == entry_id
                  and e["kind"] == contact_details.KIND_COMPANY), None)
    if data["source"] != "entries" or entry is None:
        return {"records": [], "hidden": 0}
    return await company_records(client, system, contact_id, entry["companyId"],
                                 user_id=user_id, is_admin=is_admin)


async def end_company_records(
    client: SessionClient, system: Any, contact_id: str, company_id: str, keys: list[str], *,
    end_date: Optional[str], user_id: str, is_admin: bool = False,
) -> dict[str, Any]:
    """End the contact on the ticked records of a company just ended. The
    list is worked out again here (never taken from the page): only a record
    of that company on which the person is active, and which the member may
    change, is ended. Each record stands alone: one that cannot be ended is
    named with its reason in ``recordsLeft`` and the others still are."""
    wanted = {str(k) for k in keys or []}
    choices = await company_records(client, system, contact_id, company_id,
                                    user_id=user_id, is_admin=is_admin)
    ended, left = [], []
    for row in choices["records"]:
        if row["key"] not in wanted:
            continue
        if not row["canEnd"]:
            left.append({"name": row["name"], "reason": row["reason"]})
            continue
        try:
            done = await contact_details.end_on_record(
                system, row["recordType"], row["recordId"], contact_id,
                record_name=row["name"] or "", end_date=end_date or None, member_dates=bool(end_date))
        except contact_details.ContactDetailError as exc:
            left.append({"name": row["name"], "reason": str(exc)})
            continue
        except EspoError as exc:
            log.warning("company records: %s not ended for Contact/%s: %s", row["key"], contact_id, exc)
            left.append({"name": row["name"], "reason": "The CRM did not answer. Try again from the record."})
            continue
        ended.append({"recordType": row["recordType"], "recordId": row["recordId"], "name": row["name"],
                      "where": row["where"], "endDate": done["endDate"], "fields": done["fields"]})
    return {"recordsEnded": ended, "recordsLeft": left}
