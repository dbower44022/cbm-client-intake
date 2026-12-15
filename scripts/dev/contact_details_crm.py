"""A small in-memory CRM for contact details (#136, task 3).

Used by ``tests/test_contact_details_engine.py`` and by the local copy
``scripts/dev/contact_details_check_preview.py``. It behaves as the real CRM
is read to behave (``prds/136-contact-details-plan.md``, live facts 1 and 5,
and the root ``CLAUDE.md``):

- a **list read never returns** a contact's lists of addresses and numbers,
  nor its companies; a single-record read does;
- a list page **over 200 is refused** (HTTP 403), not shortened;
- a record that is not there answers **HTTP 404**;
- a text value written as an empty string **reads back as null**;
- a Contact saved with its list of addresses or numbers takes its primary
  from the list.

No CRM, no database: nothing here touches a live system.
"""
from __future__ import annotations

import copy
import itertools
from typing import Any, Optional

from core.espo import EspoError

ENTITY = "CContactDetail"
_SINGLE_ONLY = ("emailAddressData", "phoneNumberData", "accountsIds", "accountsNames", "accountsColumns")


class Crm:
    """Records by record type and id; links by (record type, id, link)."""

    def __init__(self, *, record_type: bool = True) -> None:
        self.records: dict[str, dict[str, dict[str, Any]]] = {}
        self.links: dict[tuple[str, str, str], list[str]] = {}
        self.record_type = record_type          # whether this CRM has CContactDetail
        self.calls: list[tuple] = []            # every call, for the tests
        self.fail: set[tuple[str, str]] = set()  # (verb, record type) that answers 403
        self._ids = itertools.count(1)
        self._clock = itertools.count(1)

    # -- building --------------------------------------------------------------
    def put(self, entity: str, record: dict[str, Any]) -> dict[str, Any]:
        record = dict(record)
        record.setdefault("id", f"{entity[:3].lower()}{next(self._ids):04d}")
        record.setdefault("createdAt", f"2026-01-01 00:00:{next(self._clock):02d}")
        record.setdefault("modifiedAt", record["createdAt"])
        self.records.setdefault(entity, {})[record["id"]] = record
        return record

    def link(self, entity: str, record_id: str, link: str, *contact_ids: str) -> None:
        self.links.setdefault((entity, record_id, link), []).extend(contact_ids)

    def entries(self, **match: Any) -> list[dict[str, Any]]:
        """The Contact Detail records matching every given field."""
        return [r for r in self.records.get(ENTITY, {}).values()
                if all(r.get(k) == v for k, v in match.items())]

    def count(self, verb: str, entity: Optional[str] = None) -> int:
        return sum(1 for c in self.calls if c[0] == verb and (entity is None or c[1] == entity))

    # -- the client's calls ---------------------------------------------------
    def _refuse(self, verb: str, entity: str) -> None:
        if (verb, entity) in self.fail:
            raise EspoError(f"{verb} {entity} failed: HTTP 403 Forbidden")

    async def metadata(self, key: str) -> Any:
        self.calls.append(("metadata", key))
        if key == f"entityDefs.{ENTITY}.fields":
            return ({"kind": {"type": "enum"}, "value": {}, "endDate": {"type": "date"}}
                    if self.record_type else None)
        if key == "entityDefs.Contact.fields.phoneNumber":
            return {"type": "phone", "typeList": ["Mobile", "Office", "Home", "Fax", "Other"],
                    "defaultType": "Mobile"}
        return None

    async def get(self, entity: str, record_id: str, select: Optional[str] = None) -> dict[str, Any]:
        self.calls.append(("get", entity, record_id))
        self._refuse("get", entity)
        record = self.records.get(entity, {}).get(record_id)
        if record is None:
            raise EspoError(f"get {entity}/{record_id} failed: HTTP 404 Not Found")
        record = copy.deepcopy(record)
        if entity == "Contact" and record.get("accountsIds"):
            # A single read names each linked company, as the real CRM does.
            names = self.records.get("Account", {})
            record["accountsNames"] = {i: (names.get(i) or {}).get("name") for i in record["accountsIds"]}
        return record

    def _matches(self, record: dict[str, Any], clause: dict[str, Any]) -> bool:
        kind, attr, value = clause["type"], clause.get("attribute"), clause.get("value")
        have = record.get(attr)
        if kind == "equals":
            return have == value
        if kind == "in":
            return have in value
        if kind == "isNull":
            return have in (None, "")
        if kind == "after":
            return str(have or "") > str(value)
        raise AssertionError(f"the in-memory CRM does not know the filter {kind}")

    async def list(self, entity: str, *, where: Optional[list[dict[str, Any]]] = None,
                   select: Optional[str] = None, max_size: int = 50, offset: int = 0,
                   order_by: Optional[str] = None, order: Optional[str] = None) -> dict[str, Any]:
        self.calls.append(("list", entity, max_size, offset))
        self._refuse("list", entity)
        if max_size > 200:
            raise EspoError(f"list {entity} failed: HTTP 403 Max size should not exceed 200.")
        if entity == ENTITY and not self.record_type:
            raise EspoError(f"list {entity} failed: HTTP 404 Not Found")
        rows = [r for r in self.records.get(entity, {}).values()
                if all(self._matches(r, c) for c in where or [])]
        if order_by:
            rows.sort(key=lambda r: str(r.get(order_by) or ""), reverse=order == "desc")
        page = [{k: v for k, v in copy.deepcopy(r).items() if k not in _SINGLE_ONLY}
                for r in rows[offset:offset + max_size]]
        return {"total": len(rows), "list": page}

    async def list_related(self, entity: str, record_id: str, link: str, *,
                           select: Optional[str] = None, max_size: int = 200) -> dict[str, Any]:
        self.calls.append(("list_related", entity, record_id, link))
        self._refuse("list_related", entity)
        if max_size > 200:
            raise EspoError(f"list_related {entity} failed: HTTP 403 Max size should not exceed 200.")
        ids = self.links.get((entity, record_id, link), [])
        contacts = self.records.get("Contact", {})
        rows = [{k: v for k, v in copy.deepcopy(contacts[i]).items() if k not in _SINGLE_ONLY}
                for i in ids if i in contacts]
        return {"total": len(rows), "list": rows}

    async def find_one(self, entity: str, attribute: str, value: str, select: str = "id"):
        self.calls.append(("find_one", entity, attribute, value))
        for record in self.records.get(entity, {}).values():
            held = [record.get(attribute)]
            if entity == "Contact" and attribute in ("emailAddress", "phoneNumber"):
                held += [r.get(attribute) for r in record.get(attribute + "Data") or []]
            if any(str(h or "").lower() == str(value).lower() for h in held):
                return copy.deepcopy(record)
        return None

    @staticmethod
    def _stored(payload: dict[str, Any]) -> dict[str, Any]:
        # A text value sent as an empty string reads back as null.
        return {k: (None if v == "" else copy.deepcopy(v)) for k, v in payload.items()}

    async def create(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(("create", entity, copy.deepcopy(payload)))
        self._refuse("create", entity)
        record = self.put(entity, self._stored(payload))
        if entity == ENTITY:
            self._names(record)
        return copy.deepcopy(record)

    def _names(self, record: dict[str, Any]) -> None:
        for link, target in (("contact", "Contact"), ("company", "Account"),
                             ("partnerProfile", "CPartnerProfile"), ("sponsorProfile", "CSponsorProfile"),
                             ("engagement", "CEngagement")):
            other = self.records.get(target, {}).get(record.get(link + "Id") or "")
            if other:
                record[link + "Name"] = other.get("name")

    async def update(self, entity: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(("update", entity, record_id, copy.deepcopy(payload)))
        self._refuse("update", entity)
        record = self.records.get(entity, {}).get(record_id)
        if record is None:
            raise EspoError(f"update {entity}/{record_id} failed: HTTP 404 Not Found")
        payload = self._stored(payload)
        if entity == "Contact":
            for data, single in (("emailAddressData", "emailAddress"), ("phoneNumberData", "phoneNumber")):
                if data in payload:
                    rows = payload[data] or []
                    primary = next((r for r in rows if r.get("primary")), rows[0] if rows else None)
                    payload[single] = primary[single] if primary else None
            if "accountsIds" in payload:
                names = self.records.get("Account", {})
                payload["accountsNames"] = {i: (names.get(i) or {}).get("name") for i in payload["accountsIds"]}
            if "accountId" in payload:
                payload["accountName"] = (self.records.get("Account", {}).get(payload["accountId"] or "")
                                          or {}).get("name")
            record["modifiedAt"] = f"2026-12-15 00:00:{next(self._clock):02d}"
        record.update(payload)
        return copy.deepcopy(record)

    async def delete(self, entity: str, record_id: str) -> None:
        self.calls.append(("delete", entity, record_id))
        self._refuse("delete", entity)
        if self.records.get(entity, {}).pop(record_id, None) is None:
            raise EspoError(f"delete {entity}/{record_id} failed: HTTP 404 Not Found")


def email_row(address: str, primary: bool = False, opt_out: bool = False) -> dict[str, Any]:
    return {"emailAddress": address, "lower": address.lower(), "primary": primary,
            "optOut": opt_out, "invalid": False}


def phone_row(number: str, primary: bool = False, kind: str = "Mobile") -> dict[str, Any]:
    return {"phoneNumber": number, "primary": primary, "type": kind, "optOut": False, "invalid": False}


def contact(name: str, *, emails: tuple[str, ...] = (), phones: tuple[tuple[str, str], ...] = (),
            address: Optional[dict[str, str]] = None, companies: tuple[tuple[str, str, bool], ...] = (),
            primary_company: str = "", **more: Any) -> dict[str, Any]:
    """A Contact as a single-record read returns it. ``emails``: the first is
    the primary. ``phones``: (number, kind). ``companies``: (company id,
    title, inactive)."""
    out: dict[str, Any] = {"name": name, **more}
    if emails:
        out["emailAddress"] = emails[0]
        out["emailAddressData"] = [email_row(a, n == 0) for n, a in enumerate(emails)]
    if phones:
        out["phoneNumber"] = phones[0][0]
        out["phoneNumberData"] = [phone_row(p, n == 0, k) for n, (p, k) in enumerate(phones)]
    for part, value in (address or {}).items():
        out["address" + part] = value
    if companies:
        out["accountsIds"] = [c[0] for c in companies]
        out["accountsColumns"] = {c[0]: {"role": c[1], "isInactive": c[2]} for c in companies}
        out["accountId"] = primary_company or next((c[0] for c in companies if not c[2]), None)
    return out
