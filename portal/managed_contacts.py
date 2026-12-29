"""The Partner contact and Funder contact Reminders' reads
(``HOME_REMINDER_RULES``; ruling DR22 of prds/164-dismiss-reminders-plan.md,
task 5), and the count of how many each manager would get.

One path serves both record types, driven by ``DomainConfig``: partners and
funders never differ (Doug, 10-11-26). The rules and the words are
``portal.needs.contact_items``.

**Whose row it is.** The record's manager and its additional managers, by the
rule of the list's *My partners* filter (``sessions.service.managed_by_me``):
a fixed number of reads, never one per record. **The records themselves are
read as the member**, so a row is only ever for a record they may open (ruling
PM1 of prds/partner-manager-access-plan.md).
"""

from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Optional

from portal import needs
from portal.reminder_rules import ContactRule
from sessions import service
from sessions.config import PARTNER, SPONSOR, DomainConfig

#: Reminder type → the application its records are in.
DOMAINS: dict[str, DomainConfig] = {"partner": PARTNER, "funder": SPONSOR}
#: The one status that is reminded about. A funder with no status raises nothing.
ACTIVE = "Active"
PAGE = 200


async def active_records(cfg: DomainConfig, client: Any) -> list[dict[str, Any]]:
    """Every Active record this client may read, as ``contact_items`` takes
    them, each with its ``managerId``. The status and the cadence are asked
    for only where the CRM has them: no status field, no rows; no cadence
    (or one this member's role hides), the rules' days."""
    status = cfg.status_edit_attr or ""
    has = await service._optional_present(cfg, client, tuple(
        a for a in (status, cfg.contact_cadence_attr, cfg.contact_start_attr) if a))
    if status not in has:
        return []
    select = ",".join(dict.fromkeys(
        ("name", f"{cfg.parent_manager_link}Id", cfg.last_contact_attr, "createdAt", *has)))
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        page = (await client.list(
            cfg.parent_entity, select=select, max_size=PAGE, offset=offset,
            where=[{"type": "equals", "attribute": status, "value": ACTIVE}],
            order_by="createdAt", order="asc")).get("list") or []
        rows.extend(page)
        if len(page) < PAGE:
            break
        offset += PAGE
    return [{
        "id": r["id"], "name": r.get("name") or "(unnamed)", "status": ACTIVE,
        "managerId": r.get(f"{cfg.parent_manager_link}Id"),
        "lastContact": r.get(cfg.last_contact_attr),
        "startedDate": r.get(cfg.contact_start_attr) if cfg.contact_start_attr else None,
        "createdAt": r.get("createdAt"),
        "cadence": r.get(cfg.contact_cadence_attr) if cfg.contact_cadence_attr else None,
    } for r in rows if r.get("id") and r.get(status, ACTIVE) == ACTIVE]


async def items_for(kind: str, client: Any, system: Any, user: dict[str, Any], now: datetime,
                    rules: tuple[ContactRule, ...]) -> list[dict[str, Any]]:
    """One member's rows. ``client`` reads as the member; ``system`` is the
    organisation-wide key, which only answers which records are theirs.
    Raises when either cannot be read, so the page can say so."""
    cfg = DOMAINS[kind]
    mine, records = await asyncio.gather(
        service.managed_by_me(cfg, system, user), active_records(cfg, client))
    if mine is None or mine.state == service.MINE_UNAVAILABLE:
        raise RuntimeError(f"which {kind}s this member manages could not be read")
    if mine.state != service.MINE_OK:
        return []
    own = [r for r in records if r["managerId"] == mine.profile_id or r["id"] in mine.co_managed]
    return needs.contact_items(own, now, rules, kind)


# --- how many rows each manager would get (System Settings, Operations) ----------

async def _managers(cfg: DomainConfig, client: Any, record: dict[str, Any]) -> set[str]:
    """The record's manager and additional managers. One read a record: this
    is an occasional count, and only of records a rule has reached."""
    out = {record["managerId"]} - {None, ""}
    if await service.comanager_link_available(cfg, client):
        rows = (await client.list_related(cfg.parent_entity, record["id"], cfg.comanager_link,
                                          select="id", max_size=PAGE)).get("list") or []
        out |= {r["id"] for r in rows if r.get("id")}
    return out


async def first_day_count(client: Any, contact: dict[str, tuple[ContactRule, ...]],
                          now: Optional[datetime] = None) -> str:
    """How many Partner contact and Funder contact rows each manager would
    have on the first day, under the rules in force. Reads only, and says
    numbers only: no name and no id."""
    now = now or datetime.now(timezone.utc)
    out = ["Read only. Nothing was changed.",
           "Counted as if both types were on, whether or not they are."]
    for kind, cfg in DOMAINS.items():
        records = await active_records(cfg, client)
        rows = needs.contact_items(records, now, contact[kind], kind)
        due = {r["key"].split(":")[2] for r in rows}
        per: Counter[str] = Counter()
        nobody = 0
        for r in records:
            if r["id"] in due:
                managers = await _managers(cfg, client, r)
                per.update(managers)
                nobody += not managers
        rules = ", ".join(f"{r.percent}% or {r.days} days" for r in contact[kind])
        out += ["", f"{kind.capitalize()}s (rules: {rules})",
                f"  Active: {len(records)}; with a cadence that sets an interval: "
                f"{sum(1 for r in records if needs.reminder_rules.cadence_days(r['cadence']))}; "
                f"never contacted: {sum(1 for r in records if not r['lastContact'])}",
                f"  would have a reminder: {len(due)}; with no manager, so shown to nobody: {nobody}",
                f"  managers who would get at least one: {len(per)}"]
        out += [f"    manager {n}: {count} row{'' if count == 1 else 's'}"
                for n, (_, count) in enumerate(per.most_common(), 1)]
    out += ["", "A record with several managers counts once for each. A manager with no sign-in, or "
                "outside the application's team, is counted here and would see no rows."]
    return "\n".join(out)
