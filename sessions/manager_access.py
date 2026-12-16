"""Partner and funder managers reach their own records — the access engine.

``OPEN-ITEMS.md`` #111, ``prds/partner-manager-access-plan.md`` phase 2,
rulings PM1 to PM4 (Doug, 12-08-26). A partner's Partner Manager and every
additional manager get the partner, its company, its contacts and its
sessions; a funder's the same. The CRM's *Own* roles
(``partner-manager-own-access-crm-handoff.md``) reach a record only when the
person's login is in its ``assignedUsers``, and only for a member of the
domain's manager team. This module keeps both in line with the record's
current managers.

ONE function, :func:`sync_record`, grants and revokes. Every place that
changes who manages a partner or funder calls it after the change, passing
the managers it knows were there before, so a removal takes effect at once
(PM2). The nightly pass, :func:`run_reconciliation`, calls it on every
record to catch what an action missed.

The rules:

* **Grant.** Every current manager's login is merged into ``assignedUsers``
  on the record, its company, its contacts (the contacts link and the
  primary contact) and its sessions, and the login joins the domain's
  manager team. Merge-only: nobody else on a record is touched.
* **Revoke** (only for a manager the caller says was removed). Their login
  comes off every one of those records, their own sessions included — except
  a company or contact they still reach through another partner or funder
  they manage, an engagement they mentor, or their own mentor Contact. A
  person who then manages no record of the domain leaves its manager team.
* **The nightly pass grants and joins, and takes out of the team a person
  who manages nothing; it never removes a stamp.** It cannot tell a
  manager's stamp from a creator's or an Ambassador report's (those stamp
  partner sessions with the member), so a stamp is taken off only by the
  action that ended the management.
* **Staff are stamped and joined like anyone else** (the prompt's rule);
  their staff team keeps giving them every record.
* **Best-effort.** Nothing here raises into the user's save: every failure
  lands in the result's ``errors`` and the nightly pass repairs it.
* **Off by default** (``MANAGER_OWN_ACCESS``, read per request): with the
  switch off nothing is read or written.

Stamps are written under the org-wide API key (the ``docs.grants`` and
``assignments.stamps`` rule: access must not vary with the acting user's
role — a manager at *own* cannot stamp a colleague on a session they do not
own). Team membership is written as the provisioning administrator
(``core/admin_client.py``): EspoCRM keeps it for administrators.

Every change is recorded through ``core/action_log.py``: one row on the
partner or funder per call that changed stamps, and one row on the person's
mentor profile per team change, each with ``details["fields"]`` as
``{"from", "to"}``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from core import action_log
from core.config import Settings, get_settings
from core.espo import EspoClient, EspoError, is_not_found

from .config import PARTNER, SPONSOR, DomainConfig

log = logging.getLogger("cbm_intake.sessions.manager_access")

MENTOR_PROFILE = "CMentorProfile"
ACCOUNT = "Account"
CONTACT = "Contact"
SESSION = "CSession"
ENGAGEMENT = "CEngagement"
TEAM = "Team"
USER = "User"

#: The two domains this engine serves, in the order the nightly pass runs.
DOMAINS: tuple[DomainConfig, ...] = (PARTNER, SPONSOR)

#: The mentor's engagement links: as the mentor, and as a co-mentor.
_ENGAGEMENT_LINKS = ("engagements1", "engagements")

_PAGE = 200

#: Who the action history names for the nightly pass.
JOB = action_log.SYSTEM_ACTOR_PREFIX + "nightly clean-up, partner and funder managers"


def enabled(settings: Optional[Settings] = None) -> bool:
    """The switch, read per request."""
    settings = settings or get_settings()
    return bool(getattr(settings, "manager_own_access", False))


def domain_for(entity: str) -> Optional[DomainConfig]:
    """The domain whose record type is ``entity``, or None."""
    return next((c for c in DOMAINS if c.parent_entity == entity), None)


def system_client(settings: Settings) -> EspoClient:
    """The application's own API-key client (the ``docs.grants`` pattern)."""
    return EspoClient(
        settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds
    )


def _manager_fk(cfg: DomainConfig) -> str:
    return f"{cfg.parent_manager_link}Id"


def _login(rec: dict[str, Any]) -> Optional[str]:
    """A mentor profile's login (either assignment shape), or None."""
    return rec.get("assignedUserId") or next(iter(rec.get("assignedUsersIds") or []), None)


async def _related(client: Any, entity: str, record_id: str, link: str,
                   select: str) -> list[dict[str, Any]]:
    """A related list, or [] when the CRM has no such link (404)."""
    try:
        data = await client.list_related(entity, record_id, link, select=select, max_size=_PAGE)
    except EspoError as exc:
        if is_not_found(exc):
            return []
        raise
    rows = list(data.get("list") or [])
    if len(rows) >= _PAGE:
        log.warning("manager access: %s/%s %s has %d or more rows; only the first %d read",
                    entity, record_id, link, _PAGE, _PAGE)
    return rows


# --- who reaches what -----------------------------------------------------------


@dataclass
class _Reached:
    """What one login reaches apart from the record being changed."""
    managed: dict[str, set[str]] = field(default_factory=dict)  # entity -> record ids
    accounts: set[str] = field(default_factory=set)
    contacts: set[str] = field(default_factory=set)


class Reach:
    """Caches shared by one call or one nightly pass: every mentor profile by
    login, what each login reaches, each login's teams, the team ids.

    ``admin_factory`` is the provisioning administrator's lazy sign-in
    (``core.admin_client``); without it team membership cannot be read or
    changed, and every call says so in its ``errors``."""

    def __init__(self, client: Any, admin_factory: Any = None) -> None:
        self.client = client
        self.admin_factory = admin_factory
        self._admin: Any = None
        self._profiles: Optional[list[dict[str, Any]]] = None
        self._reached: dict[str, _Reached] = {}
        self._user_teams: dict[str, dict[str, Any]] = {}
        self._team_ids: dict[str, Optional[str]] = {}

    async def admin(self) -> Any:
        if self._admin is None:
            if self.admin_factory is None:
                raise EspoError(
                    "team membership needs the provisioning administrator sign-in "
                    "(ESPO_PROVISION_USERNAME / ESPO_PROVISION_PASSWORD), which is "
                    "not set here")
            self._admin = await self.admin_factory()
        return self._admin

    async def profiles(self) -> list[dict[str, Any]]:
        """Every mentor profile, read once (logins matched in Python — never a
        ``where`` on ``assignedUserId``, which production's field rules refuse)."""
        if self._profiles is None:
            rows: list[dict[str, Any]] = []
            offset = 0
            while True:
                data = await self.client.list(
                    MENTOR_PROFILE, select="id,name,assignedUserId,assignedUsersIds,contactRecordId",
                    max_size=_PAGE, offset=offset)
                page = data.get("list") or []
                rows.extend(page)
                if len(page) < _PAGE:
                    break
                offset += _PAGE
            self._profiles = rows
        return self._profiles

    async def profiles_of(self, user_id: str) -> list[dict[str, Any]]:
        return [p for p in await self.profiles()
                if p.get("assignedUserId") == user_id
                or user_id in (p.get("assignedUsersIds") or [])]

    async def reached(self, user_id: str) -> _Reached:
        """Every partner and funder the login manages (either link), and every
        company and contact those records and the login's engagements carry,
        plus the person's own mentor Contact."""
        if user_id in self._reached:
            return self._reached[user_id]
        from assignments import stamps  # lazy — the worker path

        got = _Reached()
        for prof in await self.profiles_of(user_id):
            if prof.get("contactRecordId"):
                got.contacts.add(prof["contactRecordId"])
            for cfg in DOMAINS:
                seen = got.managed.setdefault(cfg.parent_entity, set())
                select = f"id,{cfg.company_fk},{cfg.primary_contact_id_attr}"
                for link in (cfg.manager_owned_link, cfg.manager_comentor_link):
                    if not link:
                        continue
                    for rec in await _related(self.client, MENTOR_PROFILE, prof["id"], link, select):
                        if rec["id"] in seen:
                            continue
                        seen.add(rec["id"])
                        if rec.get(cfg.company_fk):
                            got.accounts.add(rec[cfg.company_fk])
                        if rec.get(cfg.primary_contact_id_attr):
                            got.contacts.add(rec[cfg.primary_contact_id_attr])
                        for ct in await _related(self.client, cfg.parent_entity, rec["id"],
                                                 cfg.parent_contacts_link, "id"):
                            got.contacts.add(ct["id"])
            for link in _ENGAGEMENT_LINKS:
                for eng in await _related(self.client, MENTOR_PROFILE, prof["id"], link,
                                          stamps._ENGAGEMENT_SELECT):
                    for entity, rid, _label in await stamps.related_records(self.client, eng):
                        if entity == ACCOUNT:
                            got.accounts.add(rid)
                        elif entity == CONTACT:
                            got.contacts.add(rid)
        self._reached[user_id] = got
        return got

    def forget(self, user_id: str) -> None:
        """Drop a login's cached reach (its management just changed)."""
        self._reached.pop(user_id, None)

    async def team_id(self, name: str) -> Optional[str]:
        name = (name or "").strip()
        if not name:
            return None
        if name not in self._team_ids:
            team = await self.client.find_one(TEAM, "name", name, select="id")
            self._team_ids[name] = team["id"] if team else None
        return self._team_ids[name]

    async def user_teams(self, user_id: str) -> dict[str, Any]:
        if user_id not in self._user_teams:
            admin = await self.admin()
            self._user_teams[user_id] = await admin.get(
                USER, user_id, select="teamsIds,teamsNames,defaultTeamId")
        return self._user_teams[user_id]

    async def set_team(self, user_id: str, team_id: str, team_name: str,
                       member: bool) -> Optional[tuple[list[str], list[str]]]:
        """Put the login in or take it out of one team, keeping its default
        team valid (the ``mentoradmin.service.set_mentor_teams`` rule).
        Returns (team names before, after) when a write happened."""
        user = await self.user_teams(user_id)
        current = list(user.get("teamsIds") or [])
        if (team_id in current) == member:
            return None
        names = dict(user.get("teamsNames") or {})
        names[team_id] = team_name
        new = current + [team_id] if member else [t for t in current if t != team_id]
        payload: dict[str, Any] = {"teamsIds": new}
        if not member and user.get("defaultTeamId") == team_id:
            payload["defaultTeamId"] = new[0] if new else None
        admin = await self.admin()
        await admin.update(USER, user_id, payload)
        user.update(payload)
        user["teamsNames"] = names
        return ([names.get(t, t) for t in current], [names.get(t, t) for t in new])

    async def team_members(self, team_id: str) -> list[dict[str, Any]]:
        admin = await self.admin()
        return await _related(admin, TEAM, team_id, "users", "id,name,userName")


# --- the one function -----------------------------------------------------------


def _empty_result() -> dict[str, Any]:
    return {"granted": [], "revoked": [], "kept": [], "teamJoined": [],
            "teamLeft": [], "errors": [], "records": 0, "changed": 0}


async def _manager_profiles(client: Any, cfg: DomainConfig, record_id: str,
                            record: dict[str, Any]) -> list[str]:
    """The record's current managers: the manager link, then the additional
    managers (a CRM without that link answers 404 — none)."""
    ids: list[str] = []
    if record.get(_manager_fk(cfg)):
        ids.append(record[_manager_fk(cfg)])
    for row in await _related(client, cfg.parent_entity, record_id, cfg.comanager_link, "id"):
        if row["id"] not in ids:
            ids.append(row["id"])
    return ids


async def _logins(client: Any, profile_ids: Iterable[str]) -> dict[str, tuple[str, str]]:
    """{login: (profile id, name)} for the profiles that have a login."""
    out: dict[str, tuple[str, str]] = {}
    for pid in profile_ids:
        try:
            prof = await client.get(MENTOR_PROFILE, pid,
                                    select="name,assignedUserId,assignedUsersIds")
        except EspoError as exc:
            if is_not_found(exc):
                continue
            raise
        uid = _login(prof)
        if uid and uid not in out:
            out[uid] = (pid, prof.get("name") or pid)
    return out


async def _records(client: Any, cfg: DomainConfig, record_id: str,
                   record: dict[str, Any]) -> list[tuple[str, str]]:
    """(entity, id) for the record, its company, its contacts and its sessions."""
    out: list[tuple[str, str]] = [(cfg.parent_entity, record_id)]
    if record.get(cfg.company_fk):
        out.append((ACCOUNT, record[cfg.company_fk]))
    contacts: list[str] = []
    if record.get(cfg.primary_contact_id_attr):
        contacts.append(record[cfg.primary_contact_id_attr])
    for row in await _related(client, cfg.parent_entity, record_id, cfg.parent_contacts_link, "id"):
        if row["id"] not in contacts:
            contacts.append(row["id"])
    out += [(CONTACT, c) for c in contacts]
    for row in await _related(client, cfg.parent_entity, record_id, cfg.parent_sessions_link, "id"):
        out.append((SESSION, row["id"]))
    return out


async def sync_record(
    cfg: DomainConfig,
    record_id: str,
    *,
    previous_profile_ids: Iterable[str] = (),
    settings: Optional[Settings] = None,
    client: Any = None,
    admin_factory: Any = None,
    reach: Optional[Reach] = None,
    actor_id: str = "",
    actor_name: str = "",
    app: Optional[str] = None,
    only: Optional[Iterable[tuple[str, str]]] = None,
) -> Optional[dict[str, Any]]:
    """Bring one partner's or funder's stamps and its managers' team
    membership into line with its current managers. ``previous_profile_ids``
    are mentor profiles the caller knows managed it before the change; a
    login among them that manages it no longer is revoked. ``only`` limits
    the stamps to those (entity, id) pairs (a new session). Returns what it
    did, or None with the switch off or no CRM. Never raises."""
    settings = settings or get_settings()
    if not enabled(settings) or settings.espo_dry_run or not settings.espo_api_key:
        return None
    if not cfg.company_fk or not cfg.parent_manager_link:
        return None
    result = _empty_result()
    try:
        client = client or system_client(settings)
        if reach is None:
            if admin_factory is None:
                from core.admin_client import admin_client_factory
                admin_factory = admin_client_factory(settings)
            reach = Reach(client, admin_factory)
        await _sync(settings, cfg, record_id, list(previous_profile_ids), client, reach,
                    result, only=list(only) if only is not None else None,
                    actor=(actor_name, app or cfg.title))
    except Exception as exc:  # noqa: BLE001 — never fails the user's save
        log.warning("manager access: %s %s failed: %s", cfg.parent_entity, record_id, exc)
        result["errors"].append(str(exc))
    if result["granted"] or result["revoked"]:
        await _record_stamps(cfg, record_id, result, actor_id, actor_name, app or cfg.title)
    if result["errors"]:
        log.warning("manager access: %s %s: %s", cfg.parent_entity, record_id,
                    "; ".join(result["errors"]))
    return result


async def _sync(settings: Settings, cfg: DomainConfig, record_id: str,
                previous: list[str], client: Any, reach: Reach,
                result: dict[str, Any], *, only: Optional[list[tuple[str, str]]],
                actor: tuple[str, str] = ("", "")) -> None:
    fk = _manager_fk(cfg)
    record = await client.get(
        cfg.parent_entity, record_id,
        select=f"name,{fk},{cfg.company_fk},{cfg.primary_contact_id_attr}")
    result["name"] = record.get("name")
    current = await _manager_profiles(client, cfg, record_id, record)
    desired = await _logins(client, current)
    gone = await _logins(client, [p for p in previous if p not in current])
    removed = {uid: v for uid, v in gone.items() if uid not in desired}
    records = only if only is not None else await _records(client, cfg, record_id, record)
    if only is not None:
        result["scope"] = "the new session"
    result["records"] = len(records)
    before_full = set(desired) | set(removed)
    granted: dict[str, int] = {}
    revoked: dict[str, int] = {}
    kept: list[dict[str, str]] = []
    for entity, rid in records:
        try:
            rec = await client.get(entity, rid, select="assignedUsersIds")
        except EspoError as exc:
            if is_not_found(exc):
                continue
            result["errors"].append(f"{entity} {rid}: {exc}")
            continue
        cur = list(rec.get("assignedUsersIds") or [])
        before_full = {u for u in before_full if u in cur}
        new = cur + [u for u in desired if u not in cur]
        for uid in desired:
            if uid not in cur:
                granted[uid] = granted.get(uid, 0) + 1
        for uid in removed:
            if uid not in cur:
                continue
            if entity in (ACCOUNT, CONTACT):
                reached = await reach.reached(uid)
                if rid in (reached.accounts if entity == ACCOUNT else reached.contacts):
                    kept.append({"login": removed[uid][1], "entity": entity, "id": rid})
                    continue
            new.remove(uid)
            revoked[uid] = revoked.get(uid, 0) + 1
        if new == cur:
            continue
        try:
            await client.update(entity, rid, {"assignedUsersIds": new})
            result["changed"] += 1
        except EspoError as exc:
            result["errors"].append(f"{entity} {rid}: {exc}")
            for uid in desired:
                if uid not in cur:
                    granted[uid] -= 1
            for uid in removed:
                if uid in cur and uid not in new:
                    revoked[uid] -= 1
    result["granted"] = [{"login": uid, "profileId": desired[uid][0], "name": desired[uid][1],
                          "records": n} for uid, n in granted.items() if n > 0]
    result["revoked"] = [{"login": uid, "profileId": removed[uid][0], "name": removed[uid][1],
                          "records": n} for uid, n in revoked.items() if n > 0]
    result["kept"] = kept
    result["_access"] = {
        "from": sorted((desired.get(u) or removed[u])[1] for u in before_full),
        "to": sorted(v[1] for v in desired.values()),
    }
    if only is not None:
        return  # a new session: its managers are in the team already
    await _teams(settings, cfg, desired, removed, reach, result, actor)


async def _teams(settings: Settings, cfg: DomainConfig,
                 desired: dict[str, tuple[str, str]], removed: dict[str, tuple[str, str]],
                 reach: Reach, result: dict[str, Any],
                 actor: tuple[str, str] = ("", "")) -> None:
    """Join every current manager to the domain's manager team; take out a
    removed one who manages no record of the domain any longer."""
    if not desired and not removed:
        return
    team_name = (getattr(settings, cfg.manager_team_attr or "", "") or "").strip()
    try:
        team_id = await reach.team_id(team_name)
    except EspoError as exc:
        result["errors"].append(f"the team {team_name!r} could not be read: {exc}")
        return
    if not team_id:
        result["errors"].append(f"the team {team_name!r} does not exist on this CRM")
        return
    for uid, (pid, name) in desired.items():
        await _set_member(reach, uid, pid, name, team_id, team_name, True, result,
                          actor_name=actor[0], app=actor[1])
    for uid, (pid, name) in removed.items():
        reach.forget(uid)
        try:
            still = (await reach.reached(uid)).managed.get(cfg.parent_entity)
        except EspoError as exc:
            result["errors"].append(f"what {name} still manages could not be read: {exc}")
            continue
        if not still:
            await _set_member(reach, uid, pid, name, team_id, team_name, False, result,
                              actor_name=actor[0], app=actor[1])


async def _set_member(reach: Reach, uid: str, profile_id: str, name: str, team_id: str,
                      team_name: str, member: bool, result: dict[str, Any],
                      *, actor_name: str = "", app: str = "") -> bool:
    try:
        moved = await reach.set_team(uid, team_id, team_name, member)
    except Exception as exc:  # noqa: BLE001 — reported, never raised
        verb = "put in" if member else "taken out of"
        result["errors"].append(f"{name} could not be {verb} {team_name}: {exc}")
        return False
    if moved is None:
        return False
    result["teamJoined" if member else "teamLeft"].append(
        {"login": uid, "profileId": profile_id, "name": name, "team": team_name})
    log.info("manager access: %s %s %s", name, "joined" if member else "left", team_name)
    await _log(app=app or action_log.APP_SYSTEM, category=action_log.CAT_PROVISIONING,
               action=action_log.ACT_TEAMS_CHANGED, parent_type=MENTOR_PROFILE,
               parent_id=profile_id,
               summary=(f"{'Put in' if member else 'Taken out of'} {team_name}: "
                        + ("named a manager." if member else "manages none any longer.")),
               actor_name=actor_name or JOB,
               details={"fields": {"teams": {"from": moved[0], "to": moved[1]}},
                        "team": team_name})
    return True


async def _log(**kw: Any) -> None:
    try:
        await action_log.log_action(**kw)
    except Exception as exc:  # noqa: BLE001
        log.warning("manager access: could not record %s: %s", kw.get("action"), exc)


async def _record_stamps(cfg: DomainConfig, record_id: str, result: dict[str, Any],
                         actor_id: str, actor_name: str, app: str) -> None:
    """One action-history row on the partner or funder for the stamps."""
    parts = []
    for g in result["granted"]:
        parts.append(f"access given to {g['name']} ({g['records']} record"
                     f"{'s' if g['records'] != 1 else ''})")
    for r in result["revoked"]:
        parts.append(f"access ended for {r['name']} ({r['records']} record"
                     f"{'s' if r['records'] != 1 else ''})")
    if result["kept"]:
        parts.append(f"{len(result['kept'])} company or contact kept, still reached another way")
    where = f" on {result['scope']}" if result.get("scope") else ""
    summary = f"Manager access{where}: " + "; ".join(parts) + "."
    access = result.pop("_access", None) or {}
    await _log(app=app, category=action_log.CAT_ASSIGNMENT,
               action=action_log.ACT_MANAGER_ACCESS, parent_type=cfg.parent_entity,
               parent_id=record_id, summary=summary, actor_id=actor_id,
               actor_name=actor_name or JOB,
               details={"fields": {"managerAccess": {"from": access.get("from", []),
                                                     "to": access.get("to", [])}},
                        "granted": result["granted"], "revoked": result["revoked"],
                        "kept": result["kept"]})


def public(result: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """The result as a response carries it (no internal keys)."""
    if result is None:
        return None
    return {k: v for k, v in result.items() if not k.startswith("_")}


def warning(result: Optional[dict[str, Any]]) -> Optional[str]:
    """A sentence for the user when the access could not be fully updated."""
    if not result or not result.get("errors"):
        return None
    return ("Saved. Access for the managers could not be fully updated; "
            "the nightly check will finish it.")


async def stamp_new_session(cfg: DomainConfig, record_id: str, session_id: str,
                            **kw: Any) -> Optional[dict[str, Any]]:
    """A new partner or funder session carries every manager of its parent."""
    if domain_for(cfg.parent_entity) is None:
        return None
    return await sync_record(cfg, record_id, only=[(SESSION, session_id)], **kw)


# --- outside invitees of a session (#140, task 4) -------------------------------


async def grant_outside_invitees(
    cfg: DomainConfig,
    record_id: str,
    contact_ids: Iterable[str],
    *,
    client: Any = None,
    settings: Optional[Settings] = None,
) -> Optional[dict[str, Any]]:
    """Merge a partner's or funder's current managers into the assigned users
    of Contacts invited to one of its sessions (``prds/140-session-
    invitations-plan.md``, rulings SI2 and SI3). An outside invitee is a
    Contact linked to a session and to nothing else, so nothing in
    :func:`sync_record` reaches it, and a manager whose role reads Contacts
    at *own* could not read the person back.

    **Merge-only:** nobody is removed from a Contact, here or anywhere: a
    manager who later leaves the record keeps this stamp, because the Contact
    is not one of the record's (:func:`_records`) and the revoke does not
    visit it. **Only the managers are written:** no team, nothing on the
    session or the record, and nothing at all for the invitee, who gains no
    access by being invited (SI3).

    Written under the organization-wide key (``client``; this module's own
    when none is given), as every stamp here is. **Not behind
    ``MANAGER_OWN_ACCESS``:** the callers are behind ``SESSION_INVITATIONS``,
    and where the manager roles read at *team* the stamp is what lets them
    read a Contact that carries no team. None for a domain with no manager
    roles (a mentor reads every Contact) or with no CRM. Never raises.

    Returns ``{"granted": [{"contactId", "name", "users"}], "errors": [...],
    "fields": {"Assigned users of <name>": {"from", "to"}}}``, the last in
    the shape the action history shows."""
    if domain_for(cfg.parent_entity) is None or not cfg.parent_manager_link:
        return None
    if client is None:
        settings = settings or get_settings()
        if settings.espo_dry_run or not settings.espo_api_key:
            return None
        client = system_client(settings)
    result: dict[str, Any] = {"granted": [], "errors": [], "fields": {}}
    try:
        record = await client.get(cfg.parent_entity, record_id, select=_manager_fk(cfg))
        logins = await _logins(client, await _manager_profiles(client, cfg, record_id, record))
    except Exception as exc:  # noqa: BLE001 — never fails the caller
        log.warning("outside invitees: managers of %s %s not read: %s",
                    cfg.parent_entity, record_id, exc)
        result["errors"].append(str(exc))
        return result
    for cid in dict.fromkeys(str(c) for c in contact_ids if c):
        try:
            rec = await client.get(CONTACT, cid, select="name,assignedUsersIds")
            current = list(rec.get("assignedUsersIds") or [])
            add = [uid for uid in logins if uid not in current]
            if not add:
                continue
            await client.update(CONTACT, cid, {"assignedUsersIds": current + add})
            name = rec.get("name") or cid
            result["granted"].append(
                {"contactId": cid, "name": name, "users": [logins[u][1] for u in add]})
            result["fields"][f"Assigned users of {name}"] = {
                "from": current, "to": current + add}
        except Exception as exc:  # noqa: BLE001
            log.warning("outside invitees: Contact/%s not stamped for %s %s: %s",
                        cid, cfg.parent_entity, record_id, exc)
            result["errors"].append(f"Contact {cid}: {exc}")
    return result


# --- the nightly pass -----------------------------------------------------------


async def run_reconciliation(settings: Settings, client: Any, summary: dict[str, int],
                             *, admin_factory: Any = None) -> Optional[dict[str, list[str]]]:
    """Every partner and funder through :func:`sync_record` (grants and team
    joins), then every manager-team member who manages no record of the
    domain out of the team. Adds its counts to ``summary`` and returns the
    names of what it changed, for the summary line. Does nothing with the
    switch off."""
    if not enabled(settings):
        return None
    if admin_factory is None:
        from core.admin_client import admin_client_factory
        admin_factory = admin_client_factory(settings)
    reach = Reach(client, admin_factory)
    said: dict[str, list[str]] = {"granted": [], "joined": [], "left": [], "errors": []}
    for key in ("managerRecords", "managerGranted", "managerTeamJoined", "managerTeamLeft"):
        summary.setdefault(key, 0)
    for cfg in DOMAINS:
        try:
            rows = await _all_records(client, cfg)
        except EspoError as exc:
            summary["errors"] += 1
            said["errors"].append(f"{cfg.parent_entity} listing: {exc}")
            continue
        for row in rows:
            summary["managerRecords"] += 1
            res = await sync_record(cfg, row["id"], settings=settings, client=client,
                                    reach=reach, actor_name=JOB, app=action_log.APP_SYSTEM)
            if res is None:
                continue
            for g in res["granted"]:
                summary["managerGranted"] += 1
                said["granted"].append(f"{g['name']} on {res.get('name') or row['id']}")
            for j in res["teamJoined"]:
                summary["managerTeamJoined"] += 1
                said["joined"].append(f"{j['name']} ({j['team']})")
            if res["errors"]:
                summary["errors"] += 1
                said["errors"].append(f"{res.get('name') or row['id']}: {'; '.join(res['errors'])}")
        await _leave_unused(settings, cfg, reach, summary, said)
    log.info("manager access reconciliation: %d records; access given: %s; joined: %s; "
             "left: %s; errors: %s", summary["managerRecords"],
             ", ".join(said["granted"]) or "none", ", ".join(said["joined"]) or "none",
             ", ".join(said["left"]) or "none", " | ".join(said["errors"]) or "none")
    return said


async def _all_records(client: Any, cfg: DomainConfig) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        data = await client.list(cfg.parent_entity, select="id,name", max_size=_PAGE, offset=offset)
        page = data.get("list") or []
        rows.extend(page)
        if len(page) < _PAGE:
            return rows
        offset += _PAGE


async def _leave_unused(settings: Settings, cfg: DomainConfig, reach: Reach,
                        summary: dict[str, int], said: dict[str, list[str]]) -> None:
    """Take out of the manager team everyone who manages no record of the domain."""
    team_name = (getattr(settings, cfg.manager_team_attr or "", "") or "").strip()
    try:
        team_id = await reach.team_id(team_name)
        if not team_id:
            summary["errors"] += 1
            said["errors"].append(f"the team {team_name!r} does not exist on this CRM")
            return
        members = await reach.team_members(team_id)
    except Exception as exc:  # noqa: BLE001
        summary["errors"] += 1
        said["errors"].append(f"{team_name} members: {exc}")
        return
    for member in members:
        uid = member["id"]
        result = _empty_result()
        try:
            if (await reach.reached(uid)).managed.get(cfg.parent_entity):
                continue
            profiles = await reach.profiles_of(uid)
        except EspoError as exc:
            summary["errors"] += 1
            said["errors"].append(f"{member.get('name') or uid}: {exc}")
            continue
        pid = profiles[0]["id"] if profiles else ""
        name = (profiles[0].get("name") if profiles else None) or member.get("name") or uid
        if not pid:
            # A login with no mentor profile manages nothing; its history row
            # has no record to sit on, so the log line is the record.
            log.info("manager access: %s has no mentor profile", name)
        if await _set_member(reach, uid, pid, name, team_id, team_name, False, result):
            summary["managerTeamLeft"] += 1
            said["left"].append(f"{name} ({team_name})")
        if result["errors"]:
            summary["errors"] += 1
            said["errors"].extend(result["errors"])
