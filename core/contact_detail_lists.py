"""A contact's details as four lists, for every screen that shows or edits
them (#136, ``prds/136-contact-details-plan.md``; rulings CD1, CD3, CD5, CD7
and CD12).

The engine is ``core/contact_details.py``: it alone reads and writes a
contact's emails, phones, postal addresses and companies. This module is the
layer between the engine and a screen, shared by every application so the
screens cannot differ:

- **the four lists** a form shows (:func:`contact_lists`), the labels offered
  per kind, and the six actions with their words and refusals
  (:func:`contact_list_action`). Written for Client, Partner and Funder
  Management in task 4 and moved here from ``sessions/details.py`` in task 8,
  word for word; ``sessions/details.py`` imports them under the same names;
- **the request model and the endpoints** of the actions for an application
  that is not ``sessions/`` (:func:`register_routes`): the Workspace
  Directories, Mentor Administration and My Profile;
- **what a View screen shows for reading** (:func:`view_parts`,
  :func:`history_panels`): the other current values beneath the primary ones,
  with their labels, and the ended ones under History (UI-25);
- **a save of one email, phone or postal address** from a form that still
  holds single boxes, taken through the engine (:func:`save_single_values`);
- **the people of a company**, current and former (:func:`company_contacts`).

Nothing here writes a Contact or a Contact Detail record itself.
"""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable, Optional

from fastapi import HTTPException, Request
from pydantic import BaseModel

from core import contact_details

log = logging.getLogger("cbm_intake.contact_detail_lists")

ACCOUNT = "Account"
CONTACT = "Contact"

# =====================================================================================
# Moved from sessions/details.py (task 4's code, unchanged)
# =====================================================================================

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


async def detail_labels(client: Any) -> dict[str, list[str]]:
    """The labels offered per kind. A phone's are the CRM's own kinds of
    number, so a chosen label is always copied to the built-in kind."""
    labels = {kind: list(values) for kind, values in DETAIL_LABELS.items()}
    kinds = await contact_details.phone_types(client)
    if kinds:
        labels[contact_details.KIND_PHONE] = kinds + (["Other"] if "Other" not in kinds else [])
    return labels


def _detail_row(entry: dict[str, Any], marks: dict[str, dict[str, Any]],
                primary: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """One entry as the form shows it. ``primary`` is the entry that stands
    as the primary of its kind while the nightly check has yet to move the
    mark from an entry whose planned end has come (CD13); None otherwise."""
    kind = entry["kind"]
    address = entry.get("address") or {}
    row = {
        "id": entry["id"], "kind": kind, "value": entry.get("value") or "",
        "address": address, "companyId": entry.get("companyId") or "",
        "companyName": entry.get("companyName") or "", "title": entry.get("title") or "",
        "label": entry.get("label") or "",
        "primary": (bool(entry.get("primary")) and entry["current"]) or entry is primary,
        "startDate": entry.get("startDate") or "", "endDate": entry.get("endDate") or "",
        # A planned end (CD13) is a current entry with an end date: it reads "Ends".
        "note": contact_details.plain_note(entry.get("note")), "current": entry["current"],
        # What the entry is, in words, for a pop-up's sentence.
        "text": contact_details.describe({**entry, "label": "", "title": ""}) or "",
    }
    if kind == contact_details.KIND_EMAIL and entry["current"]:
        mark = marks.get(contact_details.email_key(entry.get("value"))) or {}
        row["optOut"], row["invalid"] = bool(mark.get("optOut")), bool(mark.get("invalid"))
    return row


async def contact_lists(client: Any, system: Any, contact_id: str, *,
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
        stand_in = None
        if not any(e["primary"] for e in current):
            stand_in = contact_details.primary_entry(mine, kind)    # only after a planned end has come
        lists.append({
            "kind": kind, "title": title, "noun": noun, "labels": labels.get(kind, []),
            "current": [_detail_row(e, marks, stand_in) for e in current],
            "ended": [_detail_row(e, marks) for e in ended],
        })
    return {"contactId": contact_id, "name": contact.get("name") or "", "available": True,
            "canRemove": bool(is_admin), "today": contact_details.today_iso(),
            "labelMax": contact_details.LABEL_MAX, "titleMax": contact_details.TITLE_MAX,
            "lists": lists}


async def _detail_company(client: Any, api_client: Any, body: dict[str, Any]) -> dict[str, Any]:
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


async def _detail_entered(client: Any, api_client: Any, kind: str,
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
    client: Any, system: Any, api_client: Any, contact_id: str, action: str, *,
    entry_id: str = "", body: Optional[dict[str, Any]] = None, is_admin: bool = False,
    user_id: str = "", end_records: Any = None,
) -> dict[str, Any]:
    """Run one of the six actions through the engine and return what the
    router records and the form redraws: ``fields`` (old and new values as
    ``{"from", "to"}``), ``kind``, ``warning`` and the fresh ``lists``.

    Ending a company (task 5) may name, in ``endRecords``, that company's
    records on which the person is to become a former contact as well; what
    was done there comes back as ``recordsEnded`` and ``recordsLeft``.
    ``end_records`` is the application's own function that ends them
    (``sessions.details.end_company_records``, which knows the three kinds
    of record); an application that gives none ends the company alone.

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
        # An end date sent empty removes a planned end (CD13); one not sent is today.
        result = await contact_details.end(client, system, contact_id, entry_id,
                                           end_date=body.get("endDate") or None,
                                           member_dates=bool(body.get("endDate")),
                                           new_primary_id=str(body.get("newPrimaryId") or "") or None,
                                           cancel_planned=body.get("endDate") == "")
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
            and result.get("planned") != "removed" and body.get("endRecords") and ended.get("companyId") and end_records is not None):
        more = await end_records(
            client, system, contact_id, ended["companyId"], list(body["endRecords"]),
            end_date=ended.get("endDate") or None, user_id=user_id, is_admin=is_admin)
        if more["recordsLeft"]:
            left = "\n".join(f"{r['name']}: {r['reason']}" for r in more["recordsLeft"])
            warning = "\n\n".join(filter(None, [
                warning, "The company was ended. These records were left as they are:\n" + left]))
    view = await contact_lists(client, system, contact_id, is_admin=is_admin)
    return {**view, **more, "status": "ok", "action": action, "kind": result["kind"],
            "fields": result.get("fields") or {}, "warning": warning,
            # End with a date ahead ("set") or a planned end taken off ("removed"), CD13.
            "planned": result.get("planned") or "",
            "plannedEnd": (ended.get("plannedEnd") or "") if action == "end" else ""}


def detail_summary(action: str, kind: str, name: str, planned: str = "", when: str = "") -> str:
    """The action log's one line: what was done, never the value itself.
    ``planned`` and ``when`` are an End's planned end (CD13)."""
    verb = DETAIL_ACTIONS[action][1]
    noun = _DETAIL_NOUN.get(kind, "an entry")
    who = name or "a contact"
    if action == "end" and planned == "set":
        return f"Set {noun} of {who} to end on {when}." if when else f"Set {noun} of {who} to end later."
    if action == "end" and planned == "removed":
        return f"Removed the planned end date of {noun} of {who}."
    if action == "primary":
        return f"Made {noun} the primary one of {who}."
    if action == "add":
        return f"Added {noun} to {who}."
    if action == "remove":
        return f"Removed {noun} from {who}."
    return f"{verb} {noun} of {who}."


async def search_companies(client: Any, query: str) -> list[dict[str, Any]]:
    """The companies the member can read whose name contains ``query``, for
    the company picker of a company entry (the composer's own search)."""
    from comms import service as comms_service

    q = (query or "").strip()
    if not q:
        return []
    return await comms_service.search_companies(client, q)


# =====================================================================================
# Added in task 8: what the other screens need
# =====================================================================================

class ContactDetailIn(BaseModel):
    """One action on a contact's details (#136, task 4): what the member
    entered for an email, a phone, a postal address or a company. ``kind`` is
    read on Add only; an existing entry keeps its kind. ``newCompanyName`` is
    a company name the member confirmed as new. ``newPrimaryId`` names the
    entry that becomes primary when the primary is ended."""

    kind: str = ""
    value: str = ""
    address: Optional[dict] = None
    companyId: str = ""
    newCompanyName: str = ""
    title: str = ""
    label: str = ""
    note: str = ""
    primary: bool = False
    newPrimaryId: str = ""
    # The dates the member set (ruling CD12), as YYYY-MM-DD. None: not sent,
    # so the date is today (Add, Replace, End) or stays as it is (Correct).
    # An empty start date on Correct means the date is not known. An end
    # date on End may be after today (a planned end, CD13); sent empty on
    # End, it removes a planned end.
    startDate: Optional[str] = None
    endDate: Optional[str] = None
    # Ending a company (task 5): the keys of that company's records on which
    # the person is to become a former contact too, as the pop-up ticked them.
    endRecords: Optional[list[str]] = None


#: What the organisation-wide key's client is called by every screen but
#: Client, Partner and Funder Management (which keep ``sessions.details.
#: detail_system``). Its own function so a test and a local copy can put a CRM
#: kept in memory in its place.
def detail_system() -> Any:
    return contact_details.system_client()


def api_client(settings: Any = None) -> Any:
    """The client that creates a company confirmed as new (the intake key:
    a staff role does not hold Account create)."""
    from core.config import get_settings
    from core.espo import DryRunEspoClient, EspoClient

    settings = settings or get_settings()
    if settings.espo_dry_run:
        return DryRunEspoClient()
    return EspoClient(settings.espo_base_url, settings.espo_api_key, settings.request_timeout_seconds)


async def lists_on(system: Any = None) -> bool:
    """Whether a screen shows the lists: ``CONTACT_DETAILS`` is on and this
    CRM has the Contact Detail record type. Never raises: a screen that
    cannot tell is today's screen."""
    try:
        return await contact_details.active(system if system is not None else detail_system())
    except Exception as exc:  # noqa: BLE001 — the screen falls back to today's
        log.warning("contact details unavailable: %s", exc)
        return False


#: The Contact fields the lists take the place of in a form: one email, one
#: phone, the one postal address, and the job title (kept on the company
#: entry). A form that shows the lists leaves these boxes out.
REPLACED_FIELDS = frozenset(
    {contact_details.EMAIL, contact_details.PHONE, "address", "title"}
    | {"address" + p for p in contact_details.ADDRESS_PARTS})
#: The kinds a member manages for themselves in My Profile (the brief: their
#: own emails, phones and addresses; a company is staff's to record).
OWN_KINDS = (contact_details.KIND_EMAIL, contact_details.KIND_PHONE, contact_details.KIND_ADDRESS)
KIND_REFUSED = "That kind of entry is not changed on this page."


def _only(view: dict[str, Any], kinds: Optional[tuple[str, ...]]) -> dict[str, Any]:
    if kinds is None or not view.get("available"):
        return view
    return {**view, "lists": [entry for entry in view["lists"] if entry["kind"] in kinds]}


async def lists_for(client: Any, system: Any, contact_id: str, *, is_admin: bool = False,
                    kinds: Optional[tuple[str, ...]] = None) -> dict[str, Any]:
    """:func:`contact_lists`, kept to ``kinds`` where a page shows fewer
    than the four lists."""
    return _only(await contact_lists(client, system, contact_id, is_admin=is_admin), kinds)


async def act(client: Any, system: Any, api: Any, contact_id: str, action: str, *,
              entry_id: str = "", body: Optional[dict[str, Any]] = None, is_admin: bool = False,
              kinds: Optional[tuple[str, ...]] = None, user_id: str = "",
              end_records: Any = None) -> dict[str, Any]:
    """:func:`contact_list_action`, kept to ``kinds``: a kind the page does
    not show is refused in words before anything is read or written."""
    body = body or {}
    if kinds is not None and not (action == "remove" and not is_admin):
        if action == "add":
            if str(body.get("kind") or "") not in kinds:
                raise contact_details.ContactDetailError(KIND_REFUSED)
        elif await contact_details.active(system):
            if await _detail_kind(system, contact_id, entry_id) not in kinds:
                raise contact_details.ContactDetailError(KIND_REFUSED)
    result = await contact_list_action(client, system, api, contact_id, action,
                                       entry_id=entry_id, body=body, is_admin=is_admin,
                                       user_id=user_id, end_records=end_records)
    return _only(result, kinds)


def failure(exc: Exception) -> tuple[int, str]:
    """A refusal in the engine's own words, with its status: 403 for Remove
    by a member who is not a staff administrator, 409 where the feature is
    not switched on or the CRM has no Contact Detail, else 400 (the same
    three as Client, Partner and Funder Management)."""
    if str(exc) == REMOVE_REFUSED:
        return 403, str(exc)
    if isinstance(exc, contact_details.ContactDetailsUnavailable):
        return 409, str(exc)
    return 400, str(exc)


def register_routes(
    router: Any, prefix: str, *,
    require_user: Callable[[Any], dict],
    client_of: Callable[[Any, dict], Any],
    crm_failure: Callable[[Any, Exception, str], Exception],
    contact_of: Callable[..., Awaitable[str]],
    record: Callable[..., Awaitable[None]],
    kinds: Optional[tuple[str, ...]] = None,
    companies: bool = True,
    company_records: bool = False,
    app: str = "",
) -> None:
    """The endpoints of a contact's lists and their six actions, for an
    application that is not ``sessions/``. The paths under ``prefix``, the
    bodies and the answers are those of Client, Partner and Funder
    Management, so the one shared page script
    (``frontend/shared/contact-details.js``) serves every screen.

    - ``require_user(request)`` is the application's own gate.
    - ``client_of(request, user)`` is the member's own client.
    - ``contact_of(request, user, client)`` names the contact on the server:
      a path's contact id as it stands (the Directories), the Contact linked
      to a mentor profile (Mentor Administration), or the member's own
      Contact (My Profile, which takes no id from the page at all). It
      raises ``HTTPException`` in words when there is none.
    - ``record(request, user, client, contact_id, action, result)`` writes
      the application's own action history, with ``result["fields"]`` as the
      old and new values (``{"from", "to"}``).
    - ``kinds`` keeps the page to some of the four lists.
    - ``company_records`` (task 5's rule, for a page that shows companies):
      ending a company asks about that company's records on which the person
      is an active contact, and ends the person there as ticked. The list
      and the ending are ``sessions.details``' own (they know the three
      kinds of record and the member's right to change each); each record
      ended is recorded on that record, under ``app``.

    The member's own read of the Contact is the gate, made first by the
    engine. A phone change is copied to the person's sign-in as every other
    Contact save is (User Administration U6), best-effort.
    """
    from core.espo import EspoError

    async def _run(request: Request, action: str, body: Optional[ContactDetailIn] = None) -> dict:
        user = require_user(request)
        client = client_of(request, user)
        entry_id = str(request.path_params.get("entry_id") or "")
        try:
            contact_id = await contact_of(request, user, client)
            end_records = None
            if company_records:
                from sessions import details as record_side

                end_records = record_side.end_company_records
            result = await act(client, detail_system(), api_client(), contact_id, action,
                               entry_id=entry_id, body=body.model_dump() if body else {},
                               is_admin=bool(user.get("isAdmin")), kinds=kinds,
                               user_id=str(user.get("userId") or ""), end_records=end_records)
        except contact_details.ContactDetailError as exc:
            status, words = failure(exc)
            raise HTTPException(status_code=status, detail=words)
        except EspoError as exc:
            raise crm_failure(request, exc, "Could not change the contact's details")
        # Audit: what was done and to which kind, never the value (PII).
        log.info("contact detail %s (%s) on Contact/%s by %s", action, result.get("kind"),
                 contact_id, user.get("userName"))
        if result.get("fields") or action == "remove":
            try:
                await record(request, user, client, contact_id, action, result)
            except Exception as exc:  # noqa: BLE001 — the action already succeeded
                log.warning("contact detail %s on Contact/%s not recorded: %s", action, contact_id, exc)
        for done in result.get("recordsEnded") or []:
            # Each record the person was ended on, in that record's own history.
            from core import action_log
            from sessions import details as record_side

            await action_log.log_action(
                app=app, category=action_log.CAT_CONTACT, action=record_side.ACT_RECORD_CONTACT_ENDED,
                parent_type=done["recordType"], parent_id=done["recordId"],
                summary=record_side.record_contact_summary(True, result.get("name") or "", done["endDate"]),
                actor_id=str(user.get("userId") or ""), actor_name=user.get("name") or "",
                details={"contactId": contact_id, "fields": done["fields"]})
        if result.get("kind") == contact_details.KIND_PHONE:
            from users.contact_link import copy_on_save

            notes = [w for w in (result.get("warning"), *(await copy_on_save(contact_id))) if w]
            result["warning"] = " ".join(notes) or None
        return result

    @router.get(prefix)
    async def contact_detail_lists(request: Request) -> dict:
        """A contact's lists, each with its current entries and, apart, its
        ended ones."""
        user = require_user(request)
        client = client_of(request, user)
        try:
            contact_id = await contact_of(request, user, client)
            return await lists_for(client, detail_system(), contact_id,
                                   is_admin=bool(user.get("isAdmin")), kinds=kinds)
        except EspoError as exc:
            raise crm_failure(request, exc, "Could not load the contact's details")

    if companies:
        @router.get(prefix + "/companies")
        async def contact_detail_companies(request: Request, q: str = "") -> dict:
            """The company picker of a company entry."""
            user = require_user(request)
            client = client_of(request, user)
            try:
                return {"companies": await search_companies(client, q)}
            except EspoError as exc:
                raise crm_failure(request, exc, "Could not load companies")

    if company_records:
        @router.get(prefix + "/{entry_id}/records")
        async def contact_detail_company_records(request: Request) -> dict:
            """What ending a company asks about: that company's records on
            which the person is an active contact."""
            from sessions import details as record_side

            user = require_user(request)
            client = client_of(request, user)
            try:
                contact_id = await contact_of(request, user, client)
                return await record_side.company_records_for_entry(
                    client, detail_system(), contact_id, str(request.path_params["entry_id"]),
                    user_id=str(user.get("userId") or ""), is_admin=bool(user.get("isAdmin")))
            except EspoError as exc:
                raise crm_failure(request, exc, "Could not load the company's records")

    @router.post(prefix)
    async def contact_detail_add(body: ContactDetailIn, request: Request) -> dict:
        return await _run(request, "add", body)

    @router.put(prefix + "/{entry_id}")
    async def contact_detail_correct(body: ContactDetailIn, request: Request) -> dict:
        return await _run(request, "correct", body)

    @router.post(prefix + "/{entry_id}/replace")
    async def contact_detail_replace(body: ContactDetailIn, request: Request) -> dict:
        return await _run(request, "replace", body)

    @router.post(prefix + "/{entry_id}/end")
    async def contact_detail_end(body: ContactDetailIn, request: Request) -> dict:
        return await _run(request, "end", body)

    @router.post(prefix + "/{entry_id}/primary")
    async def contact_detail_primary(request: Request) -> dict:
        return await _run(request, "primary")

    @router.delete(prefix + "/{entry_id}")
    async def contact_detail_remove(request: Request) -> dict:
        return await _run(request, "remove")


def log_details(action: str, result: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
    """(the action log's word, its one line, its details) for one action:
    what an application's ``record`` hands to ``core/action_log.py``."""
    return (DETAIL_ACTIONS[action][0],
            detail_summary(action, result.get("kind") or "", result.get("name") or "",
                           result.get("planned") or "", result.get("plannedEnd") or ""),
            {"kind": result.get("kind"), "fields": result.get("fields") or {}})


# --- a save of one email, phone or postal address, through the engine --------------

async def save_single_values(client: Any, system: Any, contact_id: str,
                             changes: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Take the email, the phone and the postal address out of a Contact
    save and make each change through the engine, so a form that still holds
    single boxes keeps the history too. Returns (the rest of the changes,
    the old and new values as ``{"from", "to"}``).

    A changed value is a **Replace** of the primary entry (the old one is
    kept as ended, as ruling CD8 treats an edit made in the CRM); a value
    the contact already holds as another current entry becomes the primary;
    a value where there was none is an **Add**; a value emptied is an
    **End**. Where the lists are not kept (the switch off, or no Contact
    Detail on this CRM) nothing is taken out and the save is today's.

    Raises ``contact_details.ContactDetailError`` in words before anything
    of that value is written."""
    cd = contact_details
    mine = {k: v for k, v in changes.items() if k in REPLACED_FIELDS and k not in ("address", "title")}
    if not mine or not await cd.active(system):
        return changes, {}
    rest = {k: v for k, v in changes.items() if k not in mine}
    fields: dict[str, Any] = {}
    entries = (await cd.entries_for(system, [contact_id])).get(contact_id, [])

    async def one(kind: str, key: Callable[[dict[str, Any]], Any], entered: dict[str, Any], empty: bool) -> None:
        current = [e for e in entries if e["kind"] == kind and e["current"]]
        primary = next((e for e in current if e["primary"]), None)
        if empty:
            if primary:
                fields.update((await cd.end(client, system, contact_id, primary["id"]))["fields"])
            return
        want = key({**entered, "kind": kind})
        if primary and key(primary) == want:
            return
        held = next((e for e in current if key(e) == want), None)
        if held:
            done = await cd.make_primary(client, system, contact_id, held["id"])
        elif primary:
            done = await cd.replace(client, system, contact_id, primary["id"],
                                    **{k: v for k, v in entered.items()})
        else:
            done = await cd.add(client, system, contact_id, kind, primary=True, **entered)
        fields.update(done["fields"])

    if cd.EMAIL in mine:
        value = str(mine[cd.EMAIL] or "").strip()
        await one(cd.KIND_EMAIL, lambda e: cd.email_key(e.get("value")), {"value": value}, not value)
    if cd.PHONE in mine:
        value = str(mine[cd.PHONE] or "").strip()
        await one(cd.KIND_PHONE, lambda e: cd.phone_key(e.get("value")), {"value": value}, not value)
    parts = {p: mine["address" + p] for p in cd.ADDRESS_PARTS if "address" + p in mine}
    if parts:
        was = next((e["address"] for e in entries
                    if e["kind"] == cd.KIND_ADDRESS and e["current"] and e["primary"]), {})
        address = {p: str(parts[p] if p in parts else was.get(p) or "").strip() for p in cd.ADDRESS_PARTS}
        await one(cd.KIND_ADDRESS, lambda e: cd.address_key(e.get("address")), {"address": address},
                  cd.address_empty(address))
    return rest, fields


# --- what a View screen shows for reading (UI-24, UI-25) ---------------------------
# The plan's rule: the primary values as today, the other current values
# beneath them with their labels, the ended ones under a History heading.

_KIND_WORD = {contact_details.KIND_EMAIL: "email", contact_details.KIND_PHONE: "phone",
              contact_details.KIND_ADDRESS: "address", contact_details.KIND_COMPANY: "company"}
_ITEM_KIND = {contact_details.KIND_EMAIL: "email", contact_details.KIND_PHONE: "phone",
              contact_details.KIND_ADDRESS: "address"}
COMPANY_PAGE = "/directory/companies/record/{id}"


def address_lines(address: Optional[dict[str, Any]]) -> list[str]:
    """A postal address as on an envelope: one line per part, empty parts
    left out."""
    a = address or {}
    lines = [part.strip() for part in str(a.get("Street") or "").splitlines() if part.strip()]
    city = ", ".join(x for x in (str(a.get("City") or "").strip(), " ".join(
        x for x in (str(a.get("State") or "").strip(), str(a.get("PostalCode") or "").strip()) if x)) if x)
    if city:
        lines.append(city)
    country = str(a.get("Country") or "").strip()
    if country and country not in ("US", "USA", "United States"):
        lines.append(country)
    return lines


def entry_label(row: dict[str, Any]) -> str:
    """The few words above a value that is not the primary one: its label
    and what it is ("Home phone", "Sends from email"), "Other email" where
    it has no label of its own."""
    word = _KIND_WORD.get(row["kind"], "entry")
    label = str(row.get("label") or "").strip()
    if row["kind"] == contact_details.KIND_COMPANY:
        return "Other company"
    return f"{label} {word}" if label and label != "Other" else f"Other {word}"


def _company_name(row: dict[str, Any]) -> str:
    name = row.get("companyName") or "(no name)"
    return f"{name}, {row['title']}" if row.get("title") else name


def _current_item(row: dict[str, Any]) -> dict[str, Any]:
    kind = row["kind"]
    label = entry_label(row)
    if row.get("endDate"):          # a planned end (CD13): still current, until this day
        label += f", ends {_plain_date(row['endDate'])}"
    item: dict[str, Any] = {"name": "detail-" + row["id"], "label": label,
                            "always": False, "attention": None, "detail": True}
    if kind == contact_details.KIND_COMPANY:
        item.update(kind="link", value={"id": row["companyId"], "name": _company_name(row)},
                    href=COMPANY_PAGE.replace("{id}", row["companyId"]), newTab=False)
    elif kind == contact_details.KIND_ADDRESS:
        item.update(kind="address", value=address_lines(row.get("address")))
    else:
        item.update(kind=_ITEM_KIND[kind], value=row["value"])
    return item


def _history_item(row: dict[str, Any]) -> dict[str, Any]:
    """An ended entry, read as text: nothing is ever sent to it, so an
    ended email address is never a compose link. Its dates travel as parts
    the page draws in the member's own date format (UI-32)."""
    kind = row["kind"]
    if kind == contact_details.KIND_COMPANY:
        text = _company_name(row)
    elif kind == contact_details.KIND_ADDRESS:
        text = ", ".join(address_lines(row.get("address")))
    elif kind == contact_details.KIND_PHONE:
        text = _plain_phone(row["value"])
    else:
        text = row["value"]
    label = str(row.get("label") or "").strip()
    word = _KIND_WORD[kind]
    parts: list[Any] = [text, ". "]
    parts += [{"date": row["startDate"]}] if row.get("startDate") else ["Start not known"]
    parts += [" to ", {"date": row["endDate"]}]
    return {"name": "detail-" + row["id"], "kind": "parts", "always": False, "attention": None,
            "label": (f"{label} {word}" if label and label != "Other" else word.capitalize()),
            "value": {"parts": parts}, "detail": True}


def _plain_phone(value: Any) -> str:
    """A United States number as the screens show one, ``(216) 555-0123``;
    any other number as it is stored."""
    text = str(value or "")
    if len(text) == 12 and text.startswith("+1") and text[2:].isdigit():
        return f"({text[2:5]}) {text[5:8]}-{text[8:]}"
    return text


def view_parts(view: dict[str, Any]) -> dict[str, Any]:
    """A contact's lists as a View screen's items (the shape
    ``frontend/shared/viewscreen.js`` draws): per kind, the primary entry
    and the other current entries as items; and every ended entry as an
    item for the History group. ``view`` is :func:`contact_lists`' answer."""
    out: dict[str, Any] = {"primary": {}, "others": {}, "history": []}
    for entry in view.get("lists") or []:
        kind = entry["kind"]
        out["primary"][kind] = next((r for r in entry["current"] if r["primary"]), None)
        out["others"][kind] = [_current_item(r) for r in entry["current"] if not r["primary"]]
        out["history"] += [_history_item(r) for r in entry["ended"]]
    return out


def _plain_date(iso: str) -> str:
    """A date in the application's default form, ``Dec 9, 2026``, for a
    screen whose values are drawn as plain text."""
    from datetime import date

    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso or "")
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def history_panels(view: dict[str, Any]) -> list[dict[str, Any]]:
    """The same, for a screen drawn from the CRM's own detail layout (the
    Directories' older pop-up and preview): one panel of the other current
    values and one of the ended ones. Each field is marked ``detail`` so a
    page can tell it from a field of the record."""
    parts = view_parts(view)
    others, history = [], []
    for kind in (contact_details.KIND_EMAIL, contact_details.KIND_PHONE,
                 contact_details.KIND_ADDRESS, contact_details.KIND_COMPANY):
        for item in parts["others"].get(kind, []):
            value = item["value"]
            if item["kind"] == "address":
                value = "\n".join(value)
            elif item["kind"] == "link":
                value = value["name"]
            others.append({"key": item["name"], "label": item["label"], "editable": False, "detail": True,
                           "type": item["kind"] if item["kind"] in ("email", "phone", "address") else "text",
                           "value": value})
    for item in parts["history"]:
        text = "".join(p if isinstance(p, str) else _plain_date(p["date"]) for p in item["value"]["parts"])
        history.append({"key": item["name"], "label": item["label"], "type": "text", "value": text,
                        "editable": False, "detail": True})
    out = []
    if others:
        out.append({"title": "Other emails, phones, addresses and companies", "fields": others})
    if history:
        out.append({"title": "History", "fields": history})
    return out


# --- the people of a company --------------------------------------------------------

async def company_contacts(client: Any, system: Any, company_id: str, *,
                           select: str = "name,emailAddress,phoneNumber") -> Optional[dict[str, Any]]:
    """A company's people, from the engine: ``current`` (a current company
    entry names this company) and ``former`` (every entry naming it has
    ended), each with the title and the dates of the entry. The people are
    read as the member, so a contact the member may not read is not listed.
    None where the lists are not kept: the caller reads the company's own
    contacts link, as before."""
    cd = contact_details
    if not await lists_on(system):
        return None
    entries = await cd.company_entries(system, company_id)
    by_contact: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        if entry["contactId"]:
            by_contact.setdefault(entry["contactId"], []).append(entry)
    ids = list(by_contact)
    people: dict[str, dict[str, Any]] = {}
    for n in range(0, len(ids), cd.ID_BATCH):
        page = await client.list(CONTACT, select=select, max_size=cd.PAGE, order_by="name",
                                 where=[{"type": "in", "attribute": "id", "value": ids[n:n + cd.ID_BATCH]}])
        for row in page.get("list") or []:
            people[row["id"]] = row
    current, former = [], []
    for contact_id, mine in by_contact.items():
        person = people.get(contact_id)
        if person is None:
            continue
        live = [e for e in mine if e["current"]]
        entry = live[0] if live else max(mine, key=lambda e: e["endDate"])
        row = {**{k: v for k, v in person.items()}, "id": contact_id, "name": person.get("name"),
               "email": person.get("emailAddress"), "phone": person.get("phoneNumber"),
               "title": entry["title"], "startDate": entry["startDate"],
               "endDate": "" if live else entry["endDate"], "current": bool(live)}
        (current if live else former).append(row)
    current.sort(key=lambda r: str(r.get("name") or "").casefold())
    former.sort(key=lambda r: str(r.get("name") or "").casefold())
    return {"current": current, "former": former}
