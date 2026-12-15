"""The designed View screen's payload and its Edit pop-up's save (UI-25,
UI-28; the pilot of prds/ui-standards-build-plan.md phase 5, behind UI_PILOT).

Built from a :class:`directory.views.ViewArrangement`: only fields the CRM
really has are read and shown (feature-detected from metadata), every value
is read as the signed-in member (EspoCRM enforces their access), and the Edit
pop-up's groups follow the View screen's order.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from core.espo import EspoError
from sessions.details import _acl_edit_levels, _editable_for, _field_spec

from .config import DirectoryConfig
from core import contact_detail_lists as detail_lists

from .service import _Meta, company_people
from .views import ALWAYS, PERSON_NAME_PARTS, ViewArrangement

PERSON_NAME_LABELS = {"salutationName": "Salutation", "firstName": "First name",
                      "middleName": "Middle name", "lastName": "Last name",
                      "cSuffix": "Suffix", "cPreferredName": "Preferred name"}

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")

log = logging.getLogger(__name__)

ADDRESS_PARTS = ("Street", "City", "State", "PostalCode", "Country")


def _attrs(fdef: dict[str, Any], name: str, kind: str) -> list[str]:
    """The record attributes one view field needs."""
    if kind == "address" or (fdef or {}).get("type") == "address":
        return [name + p for p in ADDRESS_PARTS]
    if kind == "money":
        return [name, name + "Currency"]
    if kind in ("user", "link") or (fdef or {}).get("type") in ("link", "linkOne", "linkParent"):
        return [name + "Id", name + "Name"]
    return [name]


def _html_text(html: Any) -> str:
    """A rich text field read as plain text for the View screen: paragraphs
    and line breaks kept, tags and entities removed."""
    import html as _h
    import re as _re
    s = str(html or "")
    s = _re.sub(r"(?i)<\s*br\s*/?>", "\n", s)
    s = _re.sub(r"(?i)</\s*(p|div|li|h[1-6])\s*>", "\n", s)
    s = _re.sub(r"<[^>]+>", "", s)
    s = _h.unescape(s)
    return "\n".join(l.strip() for l in s.splitlines() if l.strip())


def _person_name(rec: dict[str, Any]) -> str:
    """A person's whole name in one line, with "goes by" for a preferred name."""
    parts = [rec.get(p) or "" for p in ("salutationName", "firstName", "middleName", "lastName")]
    name = " ".join(str(p).strip() for p in parts if str(p).strip())
    if rec.get("cSuffix"):
        name = f"{name}, {rec['cSuffix']}" if name else str(rec["cSuffix"])
    name = name or rec.get("name") or ""
    pref = (rec.get("cPreferredName") or "").strip()
    first = (rec.get("firstName") or "").strip()
    if pref and pref != first:
        name = f"{name} (goes by {pref})"
    return name


def _value(rec: dict[str, Any], name: str, kind: str, fdef: dict[str, Any]) -> Any:
    if kind == "address" or (fdef or {}).get("type") == "address":
        parts = {p: (rec.get(name + p) or "").strip() for p in ADDRESS_PARTS}
        if not any(parts.values()):
            return None
        city_line = ", ".join(x for x in (parts["City"], " ".join(
            x for x in (parts["State"], parts["PostalCode"]) if x)) if x)
        lines = [l for l in (parts["Street"].split("\n") if parts["Street"] else []) if l.strip()]
        if city_line:
            lines.append(city_line)
        if parts["Country"] and parts["Country"] not in ("US", "USA", "United States"):
            lines.append(parts["Country"])
        return lines
    if kind == "user":
        return rec.get(name + "Name") or None
    if kind == "link":
        rid, rname = rec.get(name + "Id"), rec.get(name + "Name")
        if not rid and not rname:
            return None
        return {"id": rid, "name": rname or "(no name)"}
    if kind == "money":
        amt = rec.get(name)
        if amt in (None, ""):
            return None
        return {"amount": amt, "currency": rec.get(name + "Currency") or "USD"}
    if kind == "longtext" and (fdef or {}).get("type") == "wysiwyg":
        text = _html_text(rec.get(name))
        return text or None
    if kind == "flag":
        return "Yes" if rec.get(name) else None
    if kind == "birthday":
        v = str(rec.get(name) or "")
        try:
            return f"{MONTHS[int(v[5:7]) - 1]} {int(v[8:10])}"
        except (ValueError, IndexError):
            return None
    v = rec.get(name)
    if v in ("", None, []):
        return None
    return v


async def view_payload(client: Any, cfg: DirectoryConfig, arrangement: ViewArrangement,
                       record_id: str, user_id: Optional[str]) -> dict[str, Any]:
    meta = _Meta(client, cfg.entity)
    fdefs = await meta.fields()
    labels = await meta.labels()
    present = [f for f in arrangement.fields() if f.name in fdefs or f.name in (
        "createdAt", "modifiedAt", "createdBy", "modifiedBy")
        or (f.parts and any(a in fdefs for a, _ in f.parts))]
    names: set[str] = {"id", "name", "assignedUserId", "assignedUsersIds", "createdById"}
    for f in present:
        if f.parts:
            names.update(a for a, _ in f.parts if a in fdefs)
        else:
            names.update(_attrs(fdefs.get(f.name) or {}, f.name, f.kind))
    if arrangement.person:
        names.update(p for p in PERSON_NAME_PARTS if p in fdefs)
    if arrangement.status_field and arrangement.status_field in fdefs:
        names.add(arrangement.status_field)
    names.update(g.only_if[0] for g in arrangement.groups if g.only_if and g.only_if[0] in fdefs)
    names.update(n for n in arrangement.facts if n in fdefs or (
        n.endswith("Name") and n[:-4] in fdefs))
    rec = await client.get(cfg.entity, record_id, select=",".join(sorted(names)))

    levels = await _acl_edit_levels(client, {cfg.entity})
    editable = cfg.editable and _editable_for(levels.get(cfg.entity), rec, user_id)

    groups = []
    for g in arrangement.groups:
        if g.only_if:
            kinds = rec.get(g.only_if[0]) or []
            if g.only_if[1] not in (kinds if isinstance(kinds, list) else [kinds]):
                continue
        items = []
        for f in g.fields:
            if f not in present:
                continue
            if f.parts:
                have = [(a, n) for a, n in f.parts if a in fdefs]
                pending = [n for a, n in have if rec.get(a) is not True]
                v = ("All accepted" if not pending else ", ".join(pending) + " pending") if have else None
            else:
                v = _value(rec, f.name, f.kind, fdefs.get(f.name) or {})
            if v is None and f.mark != ALWAYS:
                continue
            item = {
                "name": f.name, "label": f.label, "kind": f.kind, "value": v,
                "always": f.mark == ALWAYS,
                "attention": f.attention if (v is None and f.attention) else None,
            }
            if f.kind == "link" and v and f.href and v.get("id"):
                item["href"] = f.href.replace("{id}", str(v["id"]))
                item["newTab"] = f.new_tab
            items.append(item)
        if items:
            groups.append({"title": g.title, "long": g.long, "muted": g.title == "Record", "items": items})

    def fact(n: str) -> Optional[dict[str, Any]]:
        v = rec.get(n)
        if v in (None, "", []):
            return None
        return {"name": n, "label": dict(arrangement.fact_labels).get(n) or labels.get(n) or n, "value": v}

    # The Edit pop-up: editable fields in the View screen's order.
    spec = {s["name"]: s for s in _field_spec(fdefs, cfg.entity) if s.get("editable")}
    edit_groups = []
    name_spec = spec.get("name")
    if arrangement.person:
        parts = [dict(spec[p], label=PERSON_NAME_LABELS.get(p, p)) for p in PERSON_NAME_PARTS if p in spec]
        if parts:
            edit_groups.append({"title": "Name", "fields": parts})
    elif name_spec:
        edit_groups.append({"title": "Name", "fields": [dict(name_spec, label="Company name", required=True)]})
    for g in arrangement.groups:
        if g.title == "Record":
            continue
        if g.only_if:
            kinds = rec.get(g.only_if[0]) or []
            if g.only_if[1] not in (kinds if isinstance(kinds, list) else [kinds]):
                continue
        fields = []
        for f in g.fields:
            fdef = fdefs.get(f.name) or {}
            if f.kind == "address" or fdef.get("type") == "address":
                fields.append({"name": f.name, "label": f.label, "type": "address",
                               "parts": [f.name + p for p in ADDRESS_PARTS], "editable": True})
            elif f.parts:
                for a, n in f.parts:
                    if a in spec:
                        fields.append(dict(spec[a], label=n + " accepted"))
            elif (fdef.get("notStorable") or fdef.get("directUpdateDisabled")
                  or fdef.get("type") == "wysiwyg"):
                # Rich text notes are edited where they belong (Client,
                # Partner and Funder Management), never as raw HTML here.
                # Shown, never offered for editing: the CRM drops a write to it
                # (Contact.title, read from the company link).
                continue
            elif f.name in spec:
                s = dict(spec[f.name], label=f.label)
                if fdef.get("required"):
                    s["required"] = True
                fields.append(s)
        if fields:
            edit_groups.append({"title": g.title, "fields": fields})
    values = {k: v for k, v in rec.items()}
    facts = [x for x in (fact(n) for n in arrangement.facts) if x]
    contact_lists = False
    if arrangement.details:
        contact_lists = await _contact_details(client, record_id, groups, facts, edit_groups)
    people = await company_people(client, cfg, record_id) if arrangement.people else None

    return {
        "id": record_id,
        "entity": cfg.entity,
        "name": _person_name(rec) if arrangement.person else rec.get("name"),
        "status": fact(arrangement.status_field) if arrangement.status_field else None,
        "facts": facts,
        "groups": groups,
        "contacts": people["contacts"] if people else None,
        "formerContacts": people["former"] if people else None,
        "contactLists": contact_lists,
        "editable": editable,
        "edit": {"groups": edit_groups, "values": values},
    }


# The fields of the Contact View screen the lists stand behind (#136, task 8).
_AFTER = {"Email": "emailAddress", "Phone": "phoneNumber", "Postal address": "address"}


async def _contact_details(client: Any, record_id: str, groups: list[dict[str, Any]],
                           facts: list[dict[str, Any]], edit_groups: list[dict[str, Any]]) -> bool:
    """Where a contact's details are kept as lists (``CONTACT_DETAILS`` on
    and the CRM has Contact Detail), the Contact View screen shows them for
    reading and its Edit pop-up leaves their boxes out:

    - the primary email, phone and postal address as before, each followed
      by the contact's other current ones, with their labels;
    - Company and Role at the company from the primary current company
      entry, followed by the other current companies;
    - every ended entry in a History group, before the bookkeeping;
    - no Email, Phone, Address or Role box in the Edit pop-up: they are
      changed in the lists' own pop-up, action by action.

    Returns whether the lists are kept. Best-effort for reading: a failed
    read of the lists leaves the screen as it was."""
    system = detail_lists.detail_system()
    if not await detail_lists.lists_on(system):
        return False
    for g in edit_groups:
        g["fields"] = [f for f in g["fields"] if f["name"] not in detail_lists.REPLACED_FIELDS]
    edit_groups[:] = [g for g in edit_groups if g["fields"]]
    try:
        view = await detail_lists.contact_lists(client, system, record_id)
    except EspoError as exc:
        log.warning("contact %s: details unavailable for the View screen: %s", record_id, exc)
        return True
    if not view.get("available"):
        return True
    parts = detail_lists.view_parts(view)
    for g in groups:
        items: list[dict[str, Any]] = []
        for item in g["items"]:
            if item["name"] in ("cPrimaryCompany", "title"):
                continue        # the company and the role come from the engine, below
            items.append(item)
            for kind, name in _AFTER.items():
                if item["name"] == name:
                    items.extend(parts["others"].get(kind, []))
        if g["title"] == "At the chapter":
            company = parts["primary"].get("Company")
            at = next((n for n, it in enumerate(items) if it["name"] == "cContactType"), -1) + 1
            mine: list[dict[str, Any]] = [{
                "name": "company", "label": "Company", "kind": "link", "always": True, "attention": None,
                "value": {"id": company["companyId"], "name": company["companyName"] or "(no name)"} if company else None,
                **({"href": detail_lists.COMPANY_PAGE.replace("{id}", company["companyId"]), "newTab": False}
                   if company else {}),
            }]
            if company and company.get("title"):
                mine.append({"name": "companyTitle", "label": "Role at the company", "kind": "text",
                             "value": company["title"], "always": False, "attention": None})
            items[at:at] = mine + parts["others"].get("Company", [])
        g["items"] = items
    if parts["history"]:
        at = next((n for n, g in enumerate(groups) if g.get("muted")), len(groups))
        groups.insert(at, {"title": "History", "long": False, "muted": False, "items": parts["history"]})
    company = parts["primary"].get("Company")
    facts[:] = [f for f in facts if f["name"] not in ("cPrimaryCompanyName", "title")]
    if company:
        facts.append({"name": "company", "label": "Company", "value": company["companyName"]})
        if company.get("title"):
            facts.append({"name": "companyTitle", "label": "Role at the company", "value": company["title"]})
    return True


async def save_view_edit(client: Any, cfg: DirectoryConfig, arrangement: ViewArrangement,
                         record_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    """Save the Edit pop-up's changes: the editable fields through the
    directory's whitelisted save, the address parts the arrangement shows as
    plain text. Anything else sent is dropped."""
    from sessions.details import save_details

    meta = _Meta(client, cfg.entity)
    fdefs = await meta.fields()
    address_attrs = {f.name + p for f in arrangement.fields()
                     if f.kind == "address" or (fdefs.get(f.name) or {}).get("type") == "address"
                     for p in ADDRESS_PARTS}
    # #136, task 8: a contact's email, phone and postal address go through
    # the engine where a history is kept (the Edit pop-up no longer offers
    # them there; a page opened before the switch may still send them).
    detail_fields: dict[str, Any] = {}
    if cfg.entity == "Contact":
        changes, detail_fields = await detail_lists.save_single_values(
            client, detail_lists.detail_system(), record_id, changes)
    plain = {k: (str(v).strip() if v is not None else None) for k, v in changes.items() if k in address_attrs}
    rest = {k: v for k, v in changes.items() if k not in address_attrs}
    result: dict[str, Any] = {}
    if rest:
        result = await save_details(client, cfg.entity, record_id, rest) or {}
    if plain:
        try:
            await client.update(cfg.entity, record_id, plain)
        except EspoError:
            raise
    return {"status": "ok", "saved": sorted(list(rest) + list(plain)), **({"detail": result} if result else {}),
            **({"detailFields": detail_fields} if detail_fields else {})}
