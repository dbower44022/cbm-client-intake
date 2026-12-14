"""User Administration — the CRM logic (prds/user-administration-plan.md).

Phase 1 is read only: the list of user accounts, one account's fields
arranged as the CRM's own user screen arranges them, its effective access
in words (§ 6.2), and the person behind the account (§ 6.1).

Every read runs as the signed-in CRM administrator's own sign-in (ruling
U1). The CRM is the record of truth; nothing about a user account is
stored here.

Two things are never sent to the browser: a password (the CRM never gives
one) and an API user's key or secret (only whether one is set).
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from core.espo import EspoError
from directory.service import _Meta, _read_cell, parse_sort

log = logging.getLogger("cbm_intake.users")

APP = "User Administration"
ENTITY = "User"
PAGE = 50

#: The grid's columns, in Doug's order (12-03-26): name, user name, email,
#: status, type, teams. Fixed here rather than read from the CRM's User list
#: layout, so the teams column stays at the far right.
LIST_COLUMNS: tuple[dict[str, Any], ...] = (
    {"key": "name", "label": "Name", "link": True, "sortable": True},
    {"key": "userName", "label": "User name", "link": False, "sortable": True},
    {"key": "emailAddress", "label": "Email", "link": False, "sortable": True},
    {"key": "isActive", "label": "Status", "link": False, "sortable": True},
    {"key": "type", "label": "Type", "link": False, "sortable": True},
    {"key": "teams", "label": "Teams", "link": False, "sortable": False},
)

#: Types the CRM's own screen lets an administrator choose. ``system`` and
#: ``super-admin`` exist but cannot be set there (phase 0, § 5).
SETTABLE_TYPES = ("regular", "admin", "portal", "api")
TYPE_WORDS = {
    "regular": "Regular", "admin": "Administrator", "portal": "Portal user",
    "api": "API user", "system": "System", "super-admin": "Super administrator",
}

#: The search box matches these, any of them (never ``apiKey``, which is a
#: stored text field too).
SEARCH_FIELDS = ("userName", "firstName", "lastName", "emailAddress", "title")

#: The list's filters, by name: (label, where clauses).
FILTERS: dict[str, tuple[str, list[dict[str, Any]]]] = {
    "active": ("Active", [{"type": "isTrue", "attribute": "isActive"}]),
    "inactive": ("Inactive", [{"type": "isFalse", "attribute": "isActive"}]),
    "admin": ("Administrators", [{"type": "equals", "attribute": "type", "value": "admin"}]),
    "regular": ("Regular", [{"type": "equals", "attribute": "type", "value": "regular"}]),
    "portal": ("Portal users", [{"type": "equals", "attribute": "type", "value": "portal"}]),
    "api": ("API users", [{"type": "equals", "attribute": "type", "value": "api"}]),
}

#: Record types shown only where the CRM holds at least one of them (§ 5.1).
OPTIONAL_KINDS = {
    "portals": "Portal", "workingTimeCalendar": "WorkingTimeCalendar",
    "layoutSet": "LayoutSet", "dashboardTemplate": "DashboardTemplate",
}


# --- the list -----------------------------------------------------------------------------


def _where(q: str, filt: str) -> list[dict[str, Any]]:
    where: list[dict[str, Any]] = [
        # The CRM's own list hides its internal System user; so does this one.
        {"type": "notEquals", "attribute": "type", "value": "system"},
    ]
    q = (q or "").strip()
    if len(q) >= 2:
        anyof: list[dict[str, Any]] = [
            {"type": "contains", "attribute": f, "value": q} for f in SEARCH_FIELDS]
        # The Type column's words match too: "API" finds the API users, whose
        # names rarely say so (Doug, 12-04-26, stop 3).
        kinds = [k for k, w in TYPE_WORDS.items()
                 if k in SETTABLE_TYPES and (q.lower() in w.lower() or q.lower() in k)]
        if kinds:
            anyof.append({"type": "in", "attribute": "type", "value": kinds})
        where.append({"type": "or", "value": anyof})
    if filt in FILTERS:
        where.extend(FILTERS[filt][1])
    return where


async def list_users(client: Any, *, q: str = "", filt: str = "", page: int = 1,
                     sort: str = "") -> dict[str, Any]:
    """One page of the user list, in the columns of :data:`LIST_COLUMNS`."""
    cols = [dict(c) for c in LIST_COLUMNS]
    keys = parse_sort(sort, cols) or [("name", "asc")]
    names = ["id", "name", "userName", "emailAddress", "type", "isActive", "teamsIds", "teamsNames"]
    page = max(1, page)
    offset = (page - 1) * PAGE
    data = await client.list(
        ENTITY, select=",".join(dict.fromkeys(names)), where=_where(q, filt),
        max_size=PAGE, offset=offset, order_by=keys[0][0], order=keys[0][1])
    rows = []
    for r in data.get("list", []):
        row = {"id": r["id"]}
        for c in cols:
            names_ = r.get(c["key"] + "Names")
            if isinstance(names_, dict):  # a linkMultiple, such as teams
                ids = r.get(c["key"] + "Ids") or list(names_)
                row[c["key"]] = [names_.get(i) or i for i in ids]
            else:
                row[c["key"]] = _read_cell(r, c["key"])
        row["type"] = TYPE_WORDS.get(r.get("type") or "", r.get("type") or "")
        row["isActive"] = "Active" if r.get("isActive") else "Inactive"
        rows.append(row)
    total = data.get("total")
    if not isinstance(total, int) or total < 0:
        total = offset + len(rows)
    return {
        "columns": cols, "rows": rows, "total": total, "page": page, "pageSize": PAGE,
        "hasMore": offset + len(rows) < total,
        "sort": ",".join(f"{c}:{d}" for c, d in keys[:1]),
        "filters": [{"key": k, "label": v[0]} for k, v in FILTERS.items()],
    }


# --- one account --------------------------------------------------------------------------


def _field(label: str, value: Any, kind: str = "text", **extra: Any) -> dict[str, Any]:
    return {"label": label, "value": value, "kind": kind, **extra}


def _links(rec: dict[str, Any], name: str) -> list[dict[str, str]]:
    ids = rec.get(name + "Ids") or []
    names = rec.get(name + "Names") or {}
    return [{"id": i, "name": names.get(i) or i} for i in ids]


def _contacts(rec: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    """Every email address or phone number, the primary first."""
    rows = rec.get("emailAddressData" if kind == "email" else "phoneNumberData") or []
    out = []
    for r in rows:
        value = r.get("emailAddress") if kind == "email" else r.get("phoneNumber")
        if not value:
            continue
        out.append({"value": value, "primary": bool(r.get("primary")),
                    "type": r.get("type") or "",
                    "optOut": bool(r.get("optOut")), "invalid": bool(r.get("invalid"))})
    return sorted(out, key=lambda r: not r["primary"])


async def _kinds_in_use(client: Any) -> dict[str, bool]:
    """Whether the CRM holds any record of each optional kind. A failed read
    counts as in use: a field must never vanish because of a hiccup."""
    out: dict[str, bool] = {}
    for field, entity in OPTIONAL_KINDS.items():
        try:
            data = await client.list(entity, select="id", max_size=1)
            out[field] = bool(data.get("list")) or (data.get("total") or 0) > 0
        except EspoError:
            out[field] = True
    return out


async def _why_no_contact(client: Any, rec: dict[str, Any]) -> str:
    """Why this login has no linked Contact (U6), or empty when unknown."""
    from .contact_link import explain

    try:
        return await explain(client, rec)
    except Exception as exc:  # noqa: BLE001 — a reason is a nicety, never a failure
        log.info("users: no Contact reason for %s: %s", rec.get("id"), exc)
        return ""


async def user_detail(client: Any, user_id: str) -> dict[str, Any]:
    """One account, arranged in the CRM's own sections (§ 5)."""
    rec = await client.get(ENTITY, user_id)
    meta = _Meta(client, ENTITY)
    in_use = await _kinds_in_use(client)
    utype = rec.get("type") or ""

    async def label(name: str) -> str:
        return await meta.label(name)

    # Overview: the CRM's own detail layout, field by field.
    overview: list[dict[str, Any]] = []
    try:
        layout = await meta.layout("detail")
    except EspoError:
        layout = []
    try:
        links = await client.metadata("entityDefs.User.links") or {}
    except EspoError:
        links = {}
    placed: list[str] = []
    for panel in layout or []:
        for row in panel.get("rows") or []:
            for cell in row or []:
                if isinstance(cell, dict) and cell.get("name"):
                    placed.append(cell["name"])
    for name in placed or ["userName", "name", "title", "emailAddress", "phoneNumber", "gender"]:
        if name == "emailAddress":
            overview.append(_field(await label(name), _contacts(rec, "email"), "emails"))
        elif name == "phoneNumber":
            overview.append(_field(await label(name), _contacts(rec, "phone"), "phones"))
        elif name == "name":
            overview.append(_field(await label(name), rec.get("name") or ""))
            overview.append(_field("Salutation", rec.get("salutationName") or ""))
            overview.append(_field("First name", rec.get("firstName") or ""))
            overview.append(_field("Middle name", rec.get("middleName") or ""))
            overview.append(_field("Last name", rec.get("lastName") or ""))
        elif name == "cLinkedContact" and not rec.get(name + "Id"):
            # U6: an empty link says why, never a bare dash.
            overview.append(_field(await label(name), await _why_no_contact(client, rec)))
        elif rec.get(name + "Id") is not None or (name + "Id") in rec:
            foreign = (links.get(name) or {}).get("entity") or ""
            overview.append(_field(await label(name), {
                "id": rec.get(name + "Id"), "name": rec.get(name + "Name") or "",
                "url": record_url(foreign, rec.get(name + "Id"))}, "link", entity=name))
        else:
            overview.append(_field(await label(name), _read_cell(rec, name)))

    teams = _links(rec, "teams")
    columns_ = rec.get("teamsColumns") or {}
    for t in teams:
        t["position"] = (columns_.get(t["id"]) or {}).get("role") or ""
    access = [
        _field("Type", TYPE_WORDS.get(utype, utype)),
        _field("Active", bool(rec.get("isActive")), "bool"),
        _field("Teams", teams, "teams"),
        _field("Default team", rec.get("defaultTeamName") or ""),
        _field("Roles", _links(rec, "roles"), "list"),
    ]

    sections = [
        {"key": "overview", "title": "Overview", "fields": overview},
        {"key": "access", "title": "Teams and Access Control", "fields": access},
    ]
    if utype == "portal" or rec.get("portalsIds") or in_use.get("portals"):
        sections.append({"key": "portal", "title": "Portal", "fields": [
            _field("Portals", _links(rec, "portals"), "list"),
            _field("Portal roles", _links(rec, "portalRoles"), "list"),
            _field("Contact", {"id": rec.get("contactId"), "name": rec.get("contactName") or "",
                               "url": record_url("Contact", rec.get("contactId"))}, "link"),
            _field("Accounts", _links(rec, "accounts"), "list"),
        ]})
    if utype == "api":
        sections.append({"key": "api", "title": "API", "fields": [
            _field("Authentication method",
                   {"ApiKey": "API key", "Hmac": "HMAC"}.get(rec.get("authMethod") or "",
                                                            rec.get("authMethod") or "")),
            # Whether a key is set, never the key itself.
            _field("API key", "Set" if rec.get("apiKey") else "Not set"),
        ]})
    misc = []
    for field, words in (("workingTimeCalendar", "Working time calendar"),
                         ("layoutSet", "Layout set"), ("dashboardTemplate", "Dashboard template")):
        if rec.get(field + "Id") or in_use.get(field):
            misc.append(_field(words, rec.get(field + "Name") or ""))
    if misc:
        sections.append({"key": "misc", "title": "Misc", "fields": misc})
    sections.append({"key": "security", "title": "Sign-in and record", "fields": [
        _field("Two-factor authentication", "On" if rec.get("auth2FA") else "Off"),
        _field("Last access", rec.get("lastAccess") or "", "datetime"),
        _field("Created", rec.get("createdAt") or "", "datetime",
               by=rec.get("createdByName") or ""),
        _field("Modified", rec.get("modifiedAt") or "", "datetime"),
    ]})
    return {
        "id": rec["id"], "name": rec.get("name") or "", "userName": rec.get("userName") or "",
        "type": utype, "typeWords": TYPE_WORDS.get(utype, utype),
        "isActive": bool(rec.get("isActive")), "sections": sections,
        "linkedContact": {"id": rec.get("cLinkedContactId"),
                          "name": rec.get("cLinkedContactName") or ""},
        # The edit form's starting values (phase 2): the whitelisted fields
        # as ids and raw values, never a secret.
        "values": {**edit_values(rec), "contactOwns": contact_owns(rec)},
    }


#: Where a linked record opens in the applications (Doug, 12-04-26: the
#: Contact on a user page is a link to the contact's record page).
RECORD_PAGES = {"Contact": "/directory/contacts/record/{id}",
                "Account": "/directory/companies/record/{id}"}


def record_url(entity: str, record_id: Any) -> str:
    """The application page of a linked record, or "" where there is none."""
    page = RECORD_PAGES.get(entity or "")
    return page.format(id=record_id) if page and record_id else ""


def contact_owns(rec: dict[str, Any]) -> Optional[dict[str, str]]:
    """The Contact that owns this login's salutation, names and phone (U6),
    or None: only while copying is on and the login is linked."""
    from core.config import get_settings

    s = get_settings()
    cid = rec.get("cLinkedContactId")
    if not (s.user_contact_link and s.user_contact_copy and cid):
        return None
    return {"id": cid, "name": rec.get("cLinkedContactName") or ""}


def edit_values(rec: dict[str, Any]) -> dict[str, Any]:
    cols = rec.get("teamsColumns") or {}
    out: dict[str, Any] = {k: rec.get(k) for k in SCALAR_FIELDS}
    out["isActive"] = bool(rec.get("isActive"))
    for k in MULTI_FIELDS:
        out[k] = list(rec.get(k) or [])
    out["teamsColumns"] = {t: {"role": (cols.get(t) or {}).get("role") or ""}
                           for t in out["teamsIds"]}
    out["emailAddressData"] = [{"value": x["value"], "primary": x["primary"], "optOut": x["optOut"],
                                "invalid": x["invalid"]} for x in _contacts(rec, "email")]
    out["phoneNumberData"] = [{"value": x["value"], "type": x["type"], "primary": x["primary"],
                               "optOut": x["optOut"], "invalid": x["invalid"]}
                              for x in _contacts(rec, "phone")]
    return out


# --- effective access in words (§ 6.2) ----------------------------------------------------

#: The CRM's access levels, highest first.
LEVELS = ("all", "team", "own", "no")
LEVEL_RANK = {lv: i for i, lv in enumerate(LEVELS)}
ACTIONS = ("read", "edit", "create", "delete", "stream")
ACTION_WORDS = {"read": "Read", "edit": "Edit", "create": "Create", "delete": "Delete",
                "stream": "Stream"}
LEVEL_WORDS = {"all": "every record", "team": "their teams' records", "own": "their own records",
               "no": "none", "yes": "yes"}

#: The non-record permissions, in the CRM's own order.
PERMISSIONS = (
    ("assignmentPermission", "Assign records to"),
    ("userPermission", "See other users"),
    ("userCalendarPermission", "See other users' calendars"),
    ("messagePermission", "Post to other users' streams"),
    ("mentionPermission", "Mention other users"),
    ("portalPermission", "Portal"),
    ("groupEmailAccountPermission", "Group email accounts"),
    ("exportPermission", "Export"),
    ("massUpdatePermission", "Mass update"),
    ("auditPermission", "Audit log"),
    ("followerManagementPermission", "Manage followers"),
    ("dataPrivacyPermission", "Data privacy"),
    ("lockPermission", "Lock records"),
)
PERMISSION_WORDS = {"all": "everyone", "team": "their teams", "own": "themselves only",
                    "no": "no", "yes": "yes", "not-set": "not set"}


def _scope_shown(name: str, scope_meta: Any) -> bool:
    """A record type people work with: it has a tab in the CRM, or is custom."""
    if not isinstance(scope_meta, dict):
        return False
    return bool(scope_meta.get("entity")) and bool(
        scope_meta.get("tab") or scope_meta.get("isCustom") or scope_meta.get("customizable"))


def _level(v: Any) -> str:
    return v if isinstance(v, str) else ("yes" if v is True else "no")


async def _role_sources(client: Any, rec: dict[str, Any]) -> list[dict[str, Any]]:
    """Each role that applies to the account: its own roles and its teams'
    roles, each with where it comes from and its data."""
    wanted: dict[str, str] = {}
    for r in _links(rec, "roles"):
        wanted[r["id"]] = "the account itself"
    for t in _links(rec, "teams"):
        try:
            got = await client.list_related("Team", t["id"], "roles", select="id,name")
        except EspoError as exc:
            log.info("users: team %s roles unreadable: %s", t["id"], exc)
            continue
        for r in (got or {}).get("list", []):
            wanted.setdefault(r["id"], f"the {t['name']}")
    out = []
    for role_id, via in wanted.items():
        try:
            role = await client.get("Role", role_id)
        except EspoError as exc:
            log.info("users: role %s unreadable: %s", role_id, exc)
            continue
        out.append({"id": role_id, "name": role.get("name") or role_id, "via": via,
                    "data": role.get("data") or {}, "role": role})
    return out


def _sources_for(roles: list[dict[str, Any]], scope: str, action: str, level: str) -> list[str]:
    """The roles granting exactly this level, as "Mentor Role (through the Mentor Team)"."""
    names = []
    for r in roles:
        v = (r["data"] or {}).get(scope)
        got = _level(v.get(action)) if isinstance(v, dict) else (_level(v) if v is not None else None)
        if got == level:
            names.append(f"{r['name']} (through {r['via']})")
    return names


async def access_in_words(client: Any, user_id: str) -> dict[str, Any]:
    """The CRM's own answer for this account (``GET User/{id}/acl``, exactly
    what its Access dialog shows), put into words, each grant with the role
    it comes from."""
    rec = await client.get(ENTITY, user_id, select="id,name,type,isActive,teamsIds,teamsNames,rolesIds,rolesNames")
    utype = rec.get("type") or ""
    base = {"id": user_id, "name": rec.get("name") or "", "type": utype}
    if utype == "admin":
        return {**base, "administrator": True,
                "summary": "An administrator: the CRM checks no access rules for this account. "
                           "It can read, change and delete every record."}
    acl = await client.get(ENTITY, f"{user_id}/acl")
    scopes = await client.metadata("scopes") or {}
    labels: dict[str, str] = {}
    try:
        g = await client.i18n("Global")
        g = g.get("Global", g) if isinstance(g, dict) else {}
        labels = g.get("scopeNamesPlural") or g.get("scopeNames") or {}
    except EspoError:
        pass
    roles = await _role_sources(client, rec)
    rows, none = [], []
    for scope, value in sorted((acl.get("table") or {}).items(),
                               key=lambda kv: (labels.get(kv[0]) or kv[0]).lower()):
        if not _scope_shown(scope, scopes.get(scope)):
            continue
        label = labels.get(scope) or scope
        if not isinstance(value, dict):
            if _level(value) == "yes":
                rows.append({"scope": scope, "label": label, "actions": [
                    {"action": "access", "words": "Allowed", "level": "yes",
                     "from": _sources_for(roles, scope, "access", "yes")}]})
            else:
                none.append(label)
            continue
        if _level(value.get("read")) == "no" and _level(value.get("create")) in ("no", ""):
            none.append(label)
            continue
        acts = []
        for action in ACTIONS:
            if action not in value:
                continue
            lv = _level(value[action])
            acts.append({"action": action, "level": lv,
                         "words": f"{ACTION_WORDS[action]}: {LEVEL_WORDS.get(lv, lv)}",
                         "from": _sources_for(roles, scope, action, lv) if lv != "no" else []})
        rows.append({"scope": scope, "label": label, "actions": acts})
    perms = []
    for key, words in PERMISSIONS:
        if key not in acl:
            continue
        lv = _level(acl.get(key))
        src = [f"{r['name']} (through {r['via']})" for r in roles
               if _level(r["role"].get(key)) == lv] if lv not in ("no", "not-set") else []
        perms.append({"key": key, "label": words, "level": lv,
                      "words": PERMISSION_WORDS.get(lv, lv), "from": src})
    return {**base, "administrator": False, "scopes": rows, "noAccess": none,
            "permissions": perms,
            "roles": [{"name": r["name"], "via": r["via"]} for r in roles],
            "summary": ("This account has no role at all, so it can do nothing in the CRM."
                        if not roles else
                        f"Access comes from {len(roles)} role{'s' if len(roles) != 1 else ''}: "
                        + "; ".join(f"{r['name']} (through {r['via']})" for r in roles) + ".")}


# --- the person behind the account (§ 6.1) ------------------------------------------------


async def person(client: Any, user_id: str, *, google: Any = None,
                 faults: Optional[list[dict[str, Any]]] = None,
                 mentor_url=None) -> dict[str, Any]:
    """What this account is tied to in the chapter: its own Contact, its
    mentor profiles, its Google Workspace mailbox and its open login faults.
    Each part keeps its own error, so one failure never blanks the rest."""
    from core.login_guard import same_address
    from sessions.service import resolve_manager_profiles

    rec = await client.get(ENTITY, user_id, select="id,userName,cLinkedContactId,cLinkedContactName,type")
    user_name = rec.get("userName") or ""
    out: dict[str, Any] = {"userName": user_name, "notes": []}

    cid = rec.get("cLinkedContactId")
    out["contact"] = ({"id": cid, "name": rec.get("cLinkedContactName") or "",
                       "url": f"/directory/contacts/record/{cid}"} if cid else None)

    try:
        profiles = await resolve_manager_profiles(client, user_id)
        for p in profiles:
            p["matchesLogin"] = same_address(p.get("cbmEmail"), user_name)
            p["url"] = mentor_url(p["id"]) if mentor_url else ""
        out["mentorProfiles"] = profiles
        if len(profiles) > 1:
            out["notes"].append(f"This login is on {len(profiles)} mentor profiles; "
                                "one login belongs on one profile.")
        for p in profiles:
            if not p["matchesLogin"]:
                out["notes"].append(f"{p['name']}'s CBM email is {p.get('cbmEmail') or 'blank'}, "
                                    f"but this login is {user_name}.")
    except EspoError as exc:
        out["mentorProfiles"] = None
        out["mentorError"] = f"The mentor profiles could not be read: {exc}"

    if google is None:
        out["mailbox"] = {"state": "not-connected",
                          "words": "Google Workspace is not connected on this deployment."}
    elif "@" not in user_name:
        out["mailbox"] = {"state": "not-an-address",
                          "words": "The user name is not an email address."}
    else:
        try:
            status = await google.mailbox_status(user_name)
            state = getattr(status, "value", str(status)).lower()
        except Exception as exc:  # noqa: BLE001 — one part, its own error
            log.info("users: mailbox check failed for %s: %s", user_id, exc)
            state = "unknown"
        out["mailbox"] = {"state": state, "words": {
            "exists": f"A Google Workspace mailbox {user_name} exists.",
            "missing": f"There is no Google Workspace mailbox {user_name}.",
        }.get(state, "Google Workspace did not answer; the mailbox could not be checked.")}

    if faults is None:
        out["faults"] = None
    else:
        mine = {p["id"] for p in (out.get("mentorProfiles") or [])}
        out["faults"] = [
            {"summary": f.get("summary") or "", "firstSeen": f.get("first_seen"),
             "acknowledged": bool(f.get("ack_at"))}
            for f in faults
            if ((f.get("login") or {}).get("id") == user_id)
            or any(m.get("id") in mine for m in (f.get("mentors") or []))
        ]
    return out


# --- phase 2: create and edit -------------------------------------------------------------

#: The fields a create or an edit may send, and nothing else. Never a
#: password, a key or a system field. The edit form is drawn from the same
#: list (:func:`form_options`).
SCALAR_FIELDS = ("userName", "salutationName", "firstName", "middleName", "lastName",
                 "title", "gender", "type", "isActive", "defaultTeamId", "authMethod",
                 "contactId", "workingTimeCalendarId", "layoutSetId", "dashboardTemplateId")
MULTI_FIELDS = ("teamsIds", "rolesIds", "portalsIds", "portalRolesIds", "accountsIds")
#: Every key :func:`clean_payload` lets through.
WRITABLE = SCALAR_FIELDS + MULTI_FIELDS + ("teamsColumns", "emailAddressData", "phoneNumberData")


class Refused(Exception):
    """A change this page refuses before any write, with words for the person."""

    def __init__(self, detail: str, status: int = 400, **extra: Any) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status = status
        self.extra = extra


async def _all(client: Any, entity: str, select: str = "id,name") -> list[dict[str, Any]]:
    """Every record of a small administrative kind (teams, roles), paged at
    the CRM's limit of 200."""
    out: list[dict[str, Any]] = []
    offset = 0
    while True:
        data = await client.list(entity, select=select, max_size=200, offset=offset,
                                 order_by="name", order="asc")
        rows = data.get("list", [])
        out += [{"id": r["id"], "name": r.get("name") or r["id"]} for r in rows]
        if len(rows) < 200:
            return out
        offset += 200


async def form_options(client: Any) -> dict[str, Any]:
    """What the create and edit form offers: the teams, the roles, the
    choices of each list field, and the optional kinds only where the CRM has
    them."""
    fields = await client.metadata("entityDefs.User.fields") or {}
    in_use = await _kinds_in_use(client)

    def opts(name: str) -> list[str]:
        return [o for o in ((fields.get(name) or {}).get("options") or []) if o != ""]

    out: dict[str, Any] = {
        "teams": await _all(client, "Team"),
        "roles": await _all(client, "Role"),
        "types": [{"value": t, "label": TYPE_WORDS[t]} for t in SETTABLE_TYPES],
        "salutations": opts("salutationName"),
        "genders": opts("gender"),
        "phoneTypes": (fields.get("phoneNumber") or {}).get("typeList") or ["Mobile", "Office", "Home", "Other"],
        "authMethods": [{"value": "ApiKey", "label": "API key"}, {"value": "Hmac", "label": "HMAC"}],
        "inUse": in_use,
    }
    if in_use.get("portals"):
        out["portals"] = await _all(client, "Portal")
        out["portalRoles"] = await _all(client, "PortalRole")
    for field, entity in (("workingTimeCalendar", "WorkingTimeCalendar"), ("layoutSet", "LayoutSet"),
                          ("dashboardTemplate", "DashboardTemplate")):
        if in_use.get(field):
            out[field + "s"] = await _all(client, entity)
    return out


def _clean_contacts(rows: Any, kind: str) -> list[dict[str, Any]]:
    """Email addresses or phone numbers as the CRM takes them, exactly one
    primary when there is any."""
    key = "emailAddress" if kind == "email" else "phoneNumber"
    out: list[dict[str, Any]] = []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        value = str(r.get("value") or r.get(key) or "").strip()
        if not value:
            continue
        item = {key: value, "primary": bool(r.get("primary")),
                "optOut": bool(r.get("optOut")), "invalid": bool(r.get("invalid"))}
        if kind == "email":
            item["lower"] = value.lower()
        else:
            item["type"] = str(r.get("type") or "Mobile")
        out.append(item)
    if out and sum(1 for r in out if r["primary"]) != 1:
        for i, r in enumerate(out):
            r["primary"] = i == 0
    return out


def clean_payload(raw: dict[str, Any]) -> dict[str, Any]:
    """The whitelisted part of what the page sent, shaped for the CRM."""
    out: dict[str, Any] = {}
    for k in SCALAR_FIELDS:
        if k in raw:
            v = raw[k]
            out[k] = bool(v) if k == "isActive" else (None if v in ("", None) else str(v).strip())
    for k in MULTI_FIELDS:
        if k in raw:
            out[k] = [str(x) for x in (raw[k] or []) if x]
    if "teamsColumns" in raw:
        cols = raw["teamsColumns"] or {}
        out["teamsColumns"] = {str(t): {"role": (str((c or {}).get("role") or "").strip() or None)}
                               for t, c in cols.items()}
    for k, kind in (("emailAddressData", "email"), ("phoneNumberData", "phone")):
        if k in raw:
            rows = _clean_contacts(raw[k], kind)
            out[k] = rows
            primary = next((r for r in rows if r["primary"]), None)
            out["emailAddress" if kind == "email" else "phoneNumber"] = (
                (primary or {}).get("emailAddress" if kind == "email" else "phoneNumber"))
    if out.get("type") and out["type"] not in SETTABLE_TYPES:
        raise Refused(f"The type {out['type']} cannot be chosen here; the CRM's own screen "
                      "does not offer it either.")
    if "userName" in out:
        out["userName"] = (out["userName"] or "").lower() or None
    return out


async def mentor_profile_for(client: Any, addresses: list[str]) -> Optional[dict[str, Any]]:
    """The mentor profile whose CBM email is one of ``addresses``, if any
    (ruling U3: such a login is created in Mentor Administration)."""
    from core.login_guard import same_address

    wanted = [a for a in addresses if a and "@" in a]
    if not wanted:
        return None
    data = await client.list("CMentorProfile", select="id,name,cbmEmail,mentorStatus",
                             where=[{"type": "in", "attribute": "cbmEmail", "value": wanted}],
                             max_size=5)
    for p in data.get("list", []):
        if any(same_address(p.get("cbmEmail"), a) for a in wanted):
            return {"id": p["id"], "name": p.get("name") or "", "cbmEmail": p.get("cbmEmail") or "",
                    "mentorStatus": p.get("mentorStatus") or ""}
    return None


def _snapshot(rec: dict[str, Any]) -> dict[str, Any]:
    """What the action log records about an account: names, never ids, and
    never a secret."""
    teams = rec.get("teamsNames") or {}
    cols = rec.get("teamsColumns") or {}
    return {
        "userName": rec.get("userName"), "name": rec.get("name"),
        "salutationName": rec.get("salutationName"), "firstName": rec.get("firstName"),
        "middleName": rec.get("middleName"), "lastName": rec.get("lastName"),
        "title": rec.get("title"), "gender": rec.get("gender"),
        "type": rec.get("type"), "isActive": rec.get("isActive"),
        "defaultTeam": rec.get("defaultTeamName"),
        "teams": sorted(f"{teams.get(i) or i}" + (f" ({(cols.get(i) or {}).get('role')})"
                                                 if (cols.get(i) or {}).get("role") else "")
                        for i in (rec.get("teamsIds") or [])),
        "roles": sorted((rec.get("rolesNames") or {}).values()),
        "emailAddresses": [r.get("emailAddress") for r in (rec.get("emailAddressData") or [])],
        "phoneNumbers": [r.get("phoneNumber") for r in (rec.get("phoneNumberData") or [])],
        "portals": sorted((rec.get("portalsNames") or {}).values()),
        "portalRoles": sorted((rec.get("portalRolesNames") or {}).values()),
        "authMethod": rec.get("authMethod"),
    }


def changes(before: dict[str, Any], after: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """``{field: {"from", "to"}}`` for what moved (ruling Q5.4)."""
    b, a = _snapshot(before), _snapshot(after)
    return {k: ({"from": b.get(k), "to": a.get(k)} if before else {"to": a.get(k)})
            for k in a if b.get(k) != a.get(k)}


def _guard_self(actor_id: str, user_id: str, payload: dict[str, Any]) -> None:
    """An administrator may not lock themselves out from this page."""
    if actor_id != user_id:
        return
    if payload.get("isActive") is False:
        raise Refused("You cannot deactivate your own account here. Ask another administrator.")
    if payload.get("type") and payload["type"] != "admin":
        raise Refused("You cannot take away your own administrator type here. "
                      "Ask another administrator.")


#: The account types a person signs in with, which New Account makes only
#: for an account that is not a person (Doug, 12-14-26). An API user is never
#: a person; a portal user is left as it was.
PERSON_TYPES = ("regular", "admin")
#: The tick on New Account, in the words the page shows.
NOT_A_PERSON = "Not a person: no mailbox and no member record"


def person_refusal(registration: Optional[dict[str, str]]) -> Refused:
    """New Account never makes a person (Doug, 12-14-26: every member joins
    through the registration form, where they accept the terms and are
    reviewed; no staff screen creates one). ``registration`` is the form's
    registered title and address, or None where the form is not served."""
    form = (f"the registration form, {registration['title']}," if registration
            else "the registration form")
    return Refused(
        f"The account was not created. A person joins through {form} where they accept "
        "the terms and are reviewed. Their sign-in is then made in Mentor Administration "
        "when they are approved. For an account that is not a person, tick "
        f"{NOT_A_PERSON}.",
        status=409, registrationForm=registration or {})


async def create_user(client: Any, raw: dict[str, Any], *, send_access: bool,
                      not_a_person: bool = False,
                      registration: Optional[dict[str, str]] = None) -> dict[str, Any]:
    """Create an account that is not a person. A Regular or Administrator
    account is refused unless ``not_a_person`` is ticked (:func:`person_refusal`),
    and an address on a mentor profile is sent to Mentor Administration
    (ruling U3). With ``send_access`` the CRM emails the sign-in, with a
    password it makes; no password passes through here."""
    payload = clean_payload(raw)
    if not payload.get("type"):
        payload["type"] = "regular"
    if payload["type"] in PERSON_TYPES and not not_a_person:
        raise person_refusal(registration)
    if not payload.get("userName"):
        raise Refused("A user name is needed.")
    if not payload.get("lastName"):
        raise Refused("A last name is needed.")
    payload.setdefault("isActive", True)
    emails = [r["emailAddress"] for r in payload.get("emailAddressData") or []]
    found = await mentor_profile_for(client, [payload["userName"], *emails])
    if found:
        raise Refused(
            f"{found['cbmEmail']} is the CBM email of the mentor profile {found['name']}. "
            "A mentor's login is created in Mentor Administration, which also sets up the "
            "mailbox, the link to the profile and the Mentor Team.",
            status=409, mentorProfile=found)
    existing = await client.find_one(ENTITY, "userName", payload["userName"], select="id,name")
    if existing:
        raise Refused(f"The user name {payload['userName']} is already taken by "
                      f"{existing.get('name') or 'another account'}.", status=409,
                      existingId=existing.get("id"))
    if send_access:
        if not payload.get("emailAddress"):
            raise Refused("To email the sign-in to the person, give an email address, "
                          "or untick Email the sign-in.")
        if payload["type"] in ("regular", "admin", "portal"):
            payload["sendAccessInfo"] = True
    created = await client.create(ENTITY, payload)
    after = await client.get(ENTITY, created["id"])
    return {"id": created["id"], "after": after}


async def update_user(client: Any, user_id: str, raw: dict[str, Any], *,
                      actor_id: str) -> dict[str, Any]:
    """Send the changed fields only. A login on a mentor profile keeps its
    user name: that name is the profile's CBM email (U3)."""
    payload = clean_payload(raw)
    if not payload:
        raise Refused("Nothing was changed.")
    _guard_self(actor_id, user_id, payload)
    before = await client.get(ENTITY, user_id)
    if "userName" in payload and (payload["userName"] or "") != (before.get("userName") or "").lower():
        from sessions.service import resolve_manager_profiles

        on = await resolve_manager_profiles(client, user_id)
        if on:
            raise Refused(
                f"This login is on the mentor profile {on[0]['name']}, whose CBM email is its "
                "user name. Change it in Mentor Administration, not here.", status=409)
        if not payload["userName"]:
            raise Refused("A user name is needed.")
    owns = contact_owns(before)
    if owns:
        from .contact_link import OWNED_KEYS

        held = sorted(k for k in payload if k in OWNED_KEYS)
        if held:
            raise Refused(
                f"Salutation, first name, last name and phone come from {owns['name'] or 'the Contact'} "
                "and are copied to this login. Change them on the Contact.", status=409)
    if "lastName" in payload and not payload["lastName"]:
        raise Refused("A last name is needed.")
    if "teamsIds" in payload and payload.get("defaultTeamId") is None and "defaultTeamId" not in payload:
        if before.get("defaultTeamId") and before["defaultTeamId"] not in payload["teamsIds"]:
            payload["defaultTeamId"] = None  # a default team must be one of its teams
    await client.update(ENTITY, user_id, payload)
    after = await client.get(ENTITY, user_id)
    return {"before": before, "after": after}


# --- phase 3: account actions -------------------------------------------------------------
#
# Each action calls the CRM's own endpoint as the signed-in administrator
# (ruling U1), read from the CRM's source on crm-test 12-03-26:
#   POST UserSecurity/password/generate  {id} — a new password, emailed
#   POST UserSecurity/password/recovery  {id} — a password-change link, emailed
#   POST UserSecurity/apiKey/generate    {id} — a new key (and HMAC secret)
#   GET/PUT UserSecurity/{id}            — two-factor authentication
# The CRM has no "send access information" for an existing account; it is
# offered only on create. Its equivalent is the generated password.


async def actions_state(client: Any, user_id: str) -> dict[str, Any]:
    """What the Actions box needs: the account's type, status, email and
    two-factor state. Every button is drawn; a refusal is given in words when
    it is pressed (buttons never disabled)."""
    rec = await client.get(ENTITY, user_id,
                           select="id,name,userName,type,isActive,emailAddress,authMethod,apiKey")
    utype = rec.get("type") or ""
    two_fa: Optional[bool] = None
    if utype in ("regular", "admin"):
        try:
            sec = await client.action("GET", f"UserSecurity/{user_id}") or {}
            two_fa = bool(sec.get("auth2FA"))
        except EspoError as exc:
            log.info("users: two-factor state unreadable for %s: %s", user_id, exc)
    return {
        "id": user_id, "name": rec.get("name") or "", "userName": rec.get("userName") or "",
        "type": utype, "isActive": bool(rec.get("isActive")),
        "emailAddress": rec.get("emailAddress") or "",
        "authMethod": rec.get("authMethod") or "", "apiKeySet": bool(rec.get("apiKey")),
        "twoFactor": two_fa,
    }


def _person_kind(utype: str) -> bool:
    return utype in ("regular", "admin", "portal")


async def generate_password(client: Any, user_id: str, *, actor_id: str) -> dict[str, Any]:
    """The CRM makes a new password and emails it; the old one stops working.
    No password passes through here."""
    if actor_id == user_id:
        raise Refused("Change your own password in My settings, not here.")
    st = await actions_state(client, user_id)
    if not _person_kind(st["type"]):
        raise Refused("An API user signs in with a key, not a password. Use Generate a new API key.")
    if not st["isActive"]:
        raise Refused("This account is inactive. Activate it first; an inactive account cannot sign in.")
    if not st["emailAddress"]:
        raise Refused("This account has no email address, so the CRM has nowhere to send the "
                      "password. Add one with Edit first.")
    await client.action("POST", "UserSecurity/password/generate", {"id": user_id})
    return st


async def send_password_link(client: Any, user_id: str) -> dict[str, Any]:
    """The CRM emails a link to choose a new password; the current one keeps
    working until it is used."""
    st = await actions_state(client, user_id)
    if not _person_kind(st["type"]):
        raise Refused("An API user signs in with a key, not a password. Use Generate a new API key.")
    if not st["isActive"]:
        raise Refused("This account is inactive. The CRM sends no link to an inactive account; "
                      "activate it first.")
    if not st["emailAddress"]:
        raise Refused("This account has no email address, so the CRM has nowhere to send the "
                      "link. Add one with Edit first.")
    await client.action("POST", "UserSecurity/password/recovery", {"id": user_id})
    return st


async def reset_two_factor(client: Any, user_id: str, *, actor_id: str) -> dict[str, Any]:
    """Switch two-factor authentication off for the account, so its owner
    sets it up again at the next sign-in. The CRM's endpoint demands a
    password field but checks it only when the account is the caller's own,
    which this page refuses; the value sent is never compared."""
    if actor_id == user_id:
        raise Refused("Reset your own two-factor authentication in the CRM's own Security "
                      "dialog, which asks for your password.")
    st = await actions_state(client, user_id)
    if st["type"] not in ("regular", "admin"):
        raise Refused("Two-factor authentication applies only to regular and administrator accounts.")
    if st["twoFactor"] is None:
        raise Refused("The CRM did not say whether two-factor authentication is on for this account.")
    if not st["twoFactor"]:
        raise Refused("Two-factor authentication is already off for this account; there is "
                      "nothing to reset.")
    await client.action("PUT", f"UserSecurity/{user_id}", {"auth2FA": False, "password": "-"})
    return st


async def generate_api_key(client: Any, user_id: str) -> dict[str, Any]:
    """A new key for an API user (ruling 12-03-26, option A: shown once).
    The answer carries the key, and the HMAC secret where the account signs
    in by HMAC; the caller passes them to the page once and never stores or
    logs them."""
    st = await actions_state(client, user_id)
    if st["type"] != "api":
        raise Refused("Only an API user has an API key. This account signs in with a password.")
    rec = await client.action("POST", "UserSecurity/apiKey/generate", {"id": user_id}) or {}
    return {"state": st, "apiKey": rec.get("apiKey") or "",
            "secretKey": rec.get("secretKey") or "",
            "authMethod": rec.get("authMethod") or st["authMethod"]}


async def set_active(client: Any, user_id: str, active: bool, *, actor_id: str) -> dict[str, Any]:
    """Deactivate or activate (ruling U2: deactivate is the normal way an
    account ends). Goes through :func:`update_user`, so the self-guard and
    the action log apply."""
    return await update_user(client, user_id, {"isActive": bool(active)}, actor_id=actor_id)


async def _assigned_anywhere(client: Any, user_id: str) -> tuple[list[str], list[str]]:
    """Record types holding at least one record assigned to the account, and
    the types that could not be checked. Each type is one list call of one
    row; the Association's CRM has 44 types with an assignment field."""
    import asyncio

    scopes = await client.metadata("scopes") or {}
    names = [n for n, s in scopes.items() if isinstance(s, dict) and s.get("entity")]
    found: list[str] = []
    unchecked: list[str] = []
    sem = asyncio.Semaphore(6)

    async def one(name: str) -> None:
        async with sem:
            try:
                fields = await client.metadata(f"entityDefs.{name}.fields") or {}
            except EspoError:
                unchecked.append(name)
                return
            # A type with several assigned users has its single assigned user
            # switched off, and the CRM refuses a filter on it: that refusal
            # made 11 types "could not be checked" and every delete fail
            # (stop 3, 12-04-26). Ask such a type by its several users only.
            if "assignedUsers" in fields:
                checks = [[{"type": "linkedWith", "attribute": "assignedUsers", "value": [user_id]}]]
            elif "assignedUser" in fields:
                checks = [[{"type": "equals", "attribute": "assignedUserId", "value": user_id}]]
            else:
                checks = []
            for where in checks:
                try:
                    data = await client.list(name, select="id", where=where, max_size=1)
                except EspoError as exc:
                    log.info("users: assignment check on %s failed: %s", name, exc)
                    unchecked.append(name)
                    return
                if data.get("list") or (data.get("total") or 0) > 0:
                    found.append(name)
                    return

    await asyncio.gather(*(one(n) for n in names))
    return sorted(found), sorted(set(unchecked))


async def delete_check(client: Any, user_id: str, *, actor_id: str) -> dict[str, Any]:
    """Whether the account may be deleted (ruling U2): never signed in, and
    assigned to no record. Fails closed: a type that cannot be checked
    refuses the delete."""
    rec = await client.get(ENTITY, user_id, select="id,name,userName,type,lastAccess")
    reasons: list[str] = []
    if actor_id == user_id:
        reasons.append("This is your own account.")
    signed_in = bool(rec.get("lastAccess"))
    if not signed_in:
        try:
            log_rows = await client.list("AuthLogRecord", select="id", max_size=1, where=[
                {"type": "equals", "attribute": "userId", "value": user_id},
                {"type": "isFalse", "attribute": "isDenied"}])
            signed_in = bool(log_rows.get("list")) or (log_rows.get("total") or 0) > 0
        except EspoError as exc:
            log.info("users: sign-in log unreadable for %s: %s", user_id, exc)
            reasons.append("The CRM's sign-in log could not be read, so it is not known whether "
                           "this account has signed in.")
    if signed_in:
        reasons.append("This account has signed in before.")
    labels: dict[str, str] = {}
    try:
        g = await client.i18n("Global")
        g = g.get("Global", g) if isinstance(g, dict) else {}
        labels = g.get("scopeNamesPlural") or {}
    except EspoError:
        pass
    found, unchecked = await _assigned_anywhere(client, user_id)
    if found:
        reasons.append("Records are assigned to it: " + ", ".join(labels.get(n) or n for n in found) + ".")
    if unchecked:
        reasons.append("These record types could not be checked: "
                       + ", ".join(labels.get(n) or n for n in unchecked) + ".")
    return {"id": user_id, "name": rec.get("name") or "", "userName": rec.get("userName") or "",
            "allowed": not reasons, "reasons": reasons}


async def delete_user(client: Any, user_id: str, *, actor_id: str) -> dict[str, Any]:
    """Delete, only when :func:`delete_check` allows it; otherwise refused
    with its reasons, and Deactivate offered."""
    check = await delete_check(client, user_id, actor_id=actor_id)
    if not check["allowed"]:
        raise Refused("This account cannot be deleted here. " + " ".join(check["reasons"])
                      + " Deactivate it instead.", status=409, reasons=check["reasons"])
    before = await client.get(ENTITY, user_id)
    await client.delete(ENTITY, user_id)
    return {"before": before, "check": check}


# --- phase 3: the account's Preferences ---------------------------------------------------

#: Kinds of Preferences field this page cannot edit; the CRM's own screen
#: keeps them (the tab list, the dashboard, the default reminders).
PREF_CRM_ONLY_TYPES = ("array", "jsonArray", "jsonObject", "map", "link", "linkMultiple", "foreign")
#: The longest value the action log keeps for one Preferences field.
PREF_LOG_CHARS = 500
#: Preferences tabs not shown (Doug, 12-03-26): User Interface applies only
#: to the CRM's own screens, which members do not use; Notifications are not
#: used either.
PREF_HIDDEN_TABS = ("User Interface", "Notifications")
#: Preferences fields not shown (Doug, 12-03-26): the auto-follow panel.
PREF_HIDDEN_FIELDS = frozenset({
    "followEntityOnStreamPost", "autoFollowEntityTypeList", "followCreatedEntities",
    "followCreatedEntityTypeList", "followAsCollaborator",
})


async def _pref_option_sources(client: Any, settings: dict[str, Any]) -> dict[str, list[str]]:
    """Options the CRM's own screen computes in the browser rather than
    stating in the field's metadata (read on the Association's 12-03-26)."""
    out: dict[str, list[str]] = {}
    sfields = await client.metadata("entityDefs.Settings.fields") or {}
    out["timeZone"] = [o for o in ((sfields.get("timeZone") or {}).get("options") or []) if o]
    dt = await client.metadata("app.dateTime") or {}
    out["dateFormat"] = list(dt.get("dateFormatList") or [])
    out["timeFormat"] = list(dt.get("timeFormatList") or [])
    lang = await client.metadata("app.language") or {}
    out["language"] = list(lang.get("list") or [])
    out["theme"] = sorted((await client.metadata("themes") or {}).keys())
    out["defaultCurrency"] = list(settings.get("currencyList") or [])
    return out


async def preferences_form(client: Any, user_id: str) -> dict[str, Any]:
    """The account's Preferences, arranged as the CRM's own Preferences
    screen arranges them (``Preferences/layout/detail``), with each field's
    choices. A field this page cannot edit is named, not hidden."""
    pref = await client.get("Preferences", user_id)
    fields = await client.metadata("entityDefs.Preferences.fields") or {}
    layout = await client.layout("Preferences", "detail") or []
    try:
        i18n = await client.i18n("Preferences")
        i18n = i18n.get("Preferences", i18n) if isinstance(i18n, dict) else {}
    except EspoError:
        i18n = {}
    flabels = i18n.get("fields") or {}
    olabels = i18n.get("options") or {}
    try:
        settings = await client.action("GET", "Settings") or {}
    except EspoError:
        settings = {}
    sources = await _pref_option_sources(client, settings)
    scopes = await client.metadata("scopes") or {}
    try:
        g = await client.i18n("Global")
        g = g.get("Global", g) if isinstance(g, dict) else {}
        snames = g.get("scopeNamesPlural") or {}
    except EspoError:
        snames = {}
    entity_types = sorted((n for n, s in scopes.items() if _scope_shown(n, s)),
                          key=lambda n: (snames.get(n) or n).lower())

    def option_label(name: str, value: Any, i: int) -> str:
        lab = olabels.get(name)
        if isinstance(lab, dict) and str(value) in lab:
            return str(lab[str(value)]) or "Normal"
        if isinstance(lab, list) and isinstance(value, int) and 0 <= value < len(lab):
            return str(lab[value])
        return str(value) if value not in ("", None) else "Normal"

    sections: list[dict[str, Any]] = []
    crm_only: list[str] = []
    current: Optional[dict[str, Any]] = None
    hidden_tab = False
    for panel in layout:
        tab = str(panel.get("tabLabel") or "").replace("$label:", "")
        if current is None or tab:
            hidden_tab = tab in PREF_HIDDEN_TABS
            current = {"title": tab or "General", "fields": []}
            sections.append(current)
        if hidden_tab:
            continue
        for row in panel.get("rows") or []:
            for cell in row or []:
                if not isinstance(cell, dict) or not cell.get("name"):
                    continue
                name = cell["name"]
                if name in PREF_HIDDEN_FIELDS:
                    continue
                fd = fields.get(name) or {}
                ftype = fd.get("type") or ""
                label = flabels.get(name) or name
                if ftype in PREF_CRM_ONLY_TYPES or not ftype:
                    crm_only.append(label)
                    continue
                spec: dict[str, Any] = {"name": name, "label": label, "value": pref.get(name)}
                if ftype == "bool":
                    spec["kind"] = "bool"
                    if spec["value"] is None:
                        spec["value"] = bool(fd.get("default"))
                elif ftype in ("multiEnum", "checklist") and name.endswith("EntityTypeList"):
                    spec["kind"] = "multi"
                    spec["options"] = [{"value": n, "label": snames.get(n) or n} for n in entity_types]
                    spec["value"] = list(spec["value"] or [])
                elif ftype in ("enum", "enumInt", "varchar") and (name in sources or fd.get("options")):
                    opts = sources.get(name) or list(fd.get("options") or [])
                    spec["kind"] = "int" if ftype == "enumInt" else "enum"
                    spec["options"] = [{"value": o, "label": option_label(name, o, i)}
                                       for i, o in enumerate(opts) if o not in ("", None)]
                    if not spec["options"]:
                        crm_only.append(label)
                        continue
                    if spec["value"] in (-1, "", None):
                        # Unset here means the CRM uses its system setting;
                        # show that value, so the page shows what the CRM
                        # does (Doug, 12-03-26).
                        spec["value"] = settings.get(name)
                        if spec["value"] in (-1, ""):
                            spec["value"] = None
                elif ftype == "wysiwyg":
                    spec["kind"] = "html"
                    spec["value"] = spec["value"] or ""
                elif ftype in ("varchar", "text"):
                    spec["kind"] = "text"
                    spec["value"] = spec["value"] or ""
                else:
                    crm_only.append(label)
                    continue
                current["fields"].append(spec)
    return {"sections": [s for s in sections if s["fields"]], "crmOnly": crm_only}


def _pref_coerce(spec: dict[str, Any], value: Any) -> Any:
    kind = spec["kind"]
    if kind == "bool":
        return bool(value)
    if kind == "multi":
        allowed = {o["value"] for o in spec["options"]}
        return [str(v) for v in (value or []) if str(v) in allowed]
    if kind in ("enum", "int"):
        if value in ("", None):
            return None
        allowed = {str(o["value"]): o["value"] for o in spec["options"]}
        if str(value) not in allowed:
            raise Refused(f"{value} is not a choice for {spec['label']}.")
        return allowed[str(value)]
    if kind == "html":
        from comms.templates import sanitize_template_html

        return sanitize_template_html(str(value or ""))
    return str(value or "").strip()


def _pref_same(a: Any, b: Any) -> bool:
    if isinstance(a, list) or isinstance(b, list):
        return sorted(a or []) == sorted(b or [])
    return (a if a not in ("", None) else None) == (b if b not in ("", None) else None)


def _pref_log_value(v: Any) -> Any:
    if isinstance(v, str) and len(v) > PREF_LOG_CHARS:
        return v[:PREF_LOG_CHARS] + "…"
    return v


async def save_preferences(client: Any, user_id: str, raw: dict[str, Any]) -> dict[str, Any]:
    """Save the changed Preferences fields, and only fields the form offers
    (the form is the whitelist, read fresh from the CRM)."""
    form = await preferences_form(client, user_id)
    specs = {f["name"]: f for s in form["sections"] for f in s["fields"]}
    payload: dict[str, Any] = {}
    moved: dict[str, dict[str, Any]] = {}
    for name, value in (raw or {}).items():
        spec = specs.get(name)
        if not spec:
            continue
        new = _pref_coerce(spec, value)
        if _pref_same(new, spec["value"]):
            continue
        payload[name] = new
        moved[spec["label"]] = {"from": _pref_log_value(spec["value"]), "to": _pref_log_value(new)}
    if not payload:
        raise Refused("Nothing was changed.")
    await client.update("Preferences", user_id, payload)
    return {"changed": moved}
