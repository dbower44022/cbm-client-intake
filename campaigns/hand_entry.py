"""One lead entered by hand on the Leads tab (#155, ruling 140;
``prds/155-new-lead-by-hand-plan.md``).

**The lead is made by the import's own code**: :func:`imports.normalise`,
``_invalid_reason``, :class:`imports.KnownIndex`, :func:`imports.decide_row`,
:func:`imports.create_lead` and :func:`imports.link_match`, with the settings an
import without a template has. So a lead typed here and the same row in a file
are the same lead. Nothing about what a lead becomes is decided in this module.

What is only here:

* **the question about a repeated name** — a lead whose business name the
  chapter already holds is made only after the marketer has been shown the
  others (:func:`same_name_leads`). The import never asks;
* **one press, one lead** — the form's token (``lead_by_hand`` in the
  application's database).

Who acts (ruling 33): the lead is written, and the name looked up, as the
signed-in person; the already-known reads and the link to a matched Company run
under the org-wide API client.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Iterable, Optional

from core.espo import EspoApi, EspoError

from . import config as cfg
from . import import_templates as tpl
from . import imports, review, service
from .service import CampaignError

log = logging.getLogger("cbm_intake.campaigns.hand_entry")

ACTION = "Lead Entered by Hand"

MSG_NAME = "Enter the business name."
MSG_WEBSITE = "Enter a web address like example.org."
MSG_EMAIL = "Enter an email address like name@example.com."
MSG_ZIP = "Enter a 5-digit ZIP code."
MSG_STATE = "Choose the state from the list."
MSG_NO_ANSWER = ("The CRM did not answer, so we cannot tell whether the lead was saved. Press Add lead again. "
                 "If it was saved, you will be told it is already there.")
MSG_BUSY = "This lead is still being saved. Wait a few seconds, then press Add lead again."
MSG_NO_DATABASE = ("The lead was not saved. This system has no application database, "
                   "which adding a lead needs.")

#: The form's boxes and the import row's columns they fill.
BOXES: dict[str, str] = {
    "businessName": "business_name", "website": "website",
    "street": "mailing_street", "city": "mailing_city", "state": "mailing_state", "zip": "mailing_zip",
    "firstName": "contact_first_name", "lastName": "contact_last_name", "email": "email", "phone": "phone",
}

_SELECT = ("id,name,businessName,mailingAddressCity,mailingAddressPostalCode,leadStatus,sideExit,"
           "leadSource,createdAt")
_PAGE = 200
#: The leads read for the name comparison: this many whose name starts with the
#: first word typed, and one more read for the exact name.
NAME_CAP = 1000

_ENDINGS = frozenset({"llc", "inc", "incorporated", "corp", "corporation", "co", "ltd", "limited", "llp", "lp", "pllc"})
_STATE = re.compile(r"^[A-Za-z]{2}$")


class BoxesRefused(CampaignError):
    """What is wrong, box by box, in the words shown under each box."""

    def __init__(self, boxes: dict[str, str]):
        super().__init__(" ".join(boxes.values()))
        self.boxes = boxes


class SameName(Exception):
    """The chapter already holds leads with this name that the marketer has not
    been shown. Nothing was written."""

    def __init__(self, leads: list[dict[str, Any]]):
        super().__init__(f"{len(leads)} leads already have this name")
        self.leads = leads

    def question(self) -> dict[str, Any]:
        """What the page asks with: every lead's id, which it sends back, and
        the newest one, which it describes."""
        newest = self.leads[0]
        return {"ids": [r["id"] for r in self.leads], "total": len(self.leads),
                "newest": {"id": newest["id"], "name": newest.get("businessName") or newest.get("name") or "",
                           "city": newest.get("mailingAddressCity") or "",
                           "zip": newest.get("mailingAddressPostalCode") or "",
                           "status": newest.get("leadStatus") or "", "stopped": newest.get("sideExit") or "",
                           "source": newest.get("leadSource") or "", "createdAt": newest.get("createdAt") or ""}}


# --- the name comparison -----------------------------------------------------------------------

def name_key(name: Optional[str]) -> str:
    """One comparable form of a business name: lower case, "&" as "and", no
    punctuation, single spaces, and one company ending (LLC, Inc. …) dropped.
    A name that is only an ending keeps it."""
    text = (name or "").lower().replace("&", " and ")
    text = re.sub(r"[.'’‘`]", "", text)                 # L.L.C. is llc, Joe's is joes
    words = re.sub(r"[\W_]+", " ", text).split()
    if len(words) > 1 and words[-1] in _ENDINGS:
        words.pop()
    return " ".join(words)


def _starts(name: str) -> str:
    """What the names worth comparing start with: the first word typed, cut at
    its first punctuation mark and without a last "s", so "Joe's" and "Joes"
    each find the other. A cut that leaves one letter would read far too many,
    so the word is then used whole."""
    word = name.split()[0]
    head = re.match(r"\w+", word)
    start = head.group(0) if head else ""
    if len(start) > 3 and start[-1] in "sS":
        start = start[:-1]
    return start if len(start) > 1 else word


async def same_name_leads(client: EspoApi, name: str) -> list[dict[str, Any]]:
    """Every lead with this business name, newest first, at any status.
    Raises :class:`EspoError`: this check is the only guard against a second
    lead, so a failed read is never taken for "none"."""
    key = name_key(name)
    if not key:
        return []
    found: dict[str, dict[str, Any]] = {}

    async def read(kind: str, value: str, cap: int) -> None:
        offset = 0
        while offset < cap:
            page = await client.list(cfg.PROSPECT, select=_SELECT, max_size=_PAGE, offset=offset,
                                     order_by="createdAt", order="desc",
                                     where=[{"type": kind, "attribute": "businessName", "value": value}])
            rows = page.get("list", [])
            for r in rows:
                if name_key(r.get("businessName")) == key:
                    found[r["id"]] = r
            if len(rows) < _PAGE:
                return
            offset += _PAGE

    await read("startsWith", _starts(name), NAME_CAP)
    await read("equals", name, _PAGE)
    return sorted(found.values(), key=lambda r: r.get("createdAt") or "", reverse=True)


# --- what was typed ------------------------------------------------------------------------------

def row_from(typed: dict[str, Any]) -> dict[str, Any]:
    """The boxes as one import row, checked. Raises :class:`BoxesRefused`."""
    values = {box: re.sub(r"\s+", " ", str(typed.get(box) or "")).strip() for box in BOXES}
    wrong: dict[str, str] = {}
    for box, message in (("website", MSG_WEBSITE), ("email", MSG_EMAIL)):
        try:
            # The check the lead's page uses; it gives a bare address its https://.
            checked = review.contact_changes({}, values["website"] if box == "website" else None,
                                             values["email"] if box == "email" else None)
            values[box] = checked.get(box, "")
        except CampaignError:
            wrong[box] = message
    if values["state"] and not _STATE.match(values["state"]):
        wrong["state"] = MSG_STATE                    # normalise would make "TE" of "Texas"
    row = imports.normalise({column: values[box] for box, column in BOXES.items()})
    reason = imports._invalid_reason(row, address_required=False)
    if reason == imports.REASON_NO_NAME:
        wrong["businessName"] = MSG_NAME
        # The name is looked at first, so the ZIP code has not been checked yet.
        reason = imports._invalid_reason({**row, "business_name": "-"}, address_required=False)
    if reason == imports.REASON_ZIP:
        wrong["zip"] = MSG_ZIP
    if wrong:
        raise BoxesRefused({box: wrong[box] for box in BOXES if box in wrong})
    return row


async def check_source(client: EspoApi, source: str) -> None:
    """The form's four Lead Sources only, and only where the CRM has the choice
    that puts the button on the page."""
    if source not in cfg.HAND_SOURCES:
        raise CampaignError("Choose a Lead Source: " + ", ".join(cfg.HAND_SOURCES) + ".")
    have = (await service._enum_options(client, cfg.PROSPECT, ("leadSource",)))["leadSource"]
    for needed in (cfg.SOURCE_BY_HAND, source):
        if needed not in have:
            raise CampaignError(f"The lead was not saved. The CRM has no Lead Source called {needed}. "
                                "Ask a CRM administrator to add it.")


# --- the entry -----------------------------------------------------------------------------------

async def enter_lead(user_client: EspoApi, api_client: EspoApi, store, *, typed: dict[str, Any], source: str,
                     token: str, seen: Iterable[str], person: str, ladder: bool) -> dict[str, Any]:
    """Make the lead. Returns ``{"answer", "payload", "shown", "repeat"}``:
    what the page is told, what was written, the same-name leads the marketer
    had been shown, and whether an earlier press of this form had already made
    it (then nothing was written).

    Raises :class:`CampaignError` for something to put right,
    :class:`SameName` to ask, ``HandEntryBusy`` while another press is still
    saving, and :class:`EspoError` when the CRM refuses or does not answer.
    After any of them the token is free for the next press."""
    await check_source(user_client, source)
    row = row_from(typed)
    settings = tpl.plan_settings(None, door=source, qualified_by=person, enters_at=tpl.ENTERS_QUALIFIED)
    claim, earlier = await store.claim_hand_entry(token, person)
    if earlier is not None:
        return {"answer": earlier, "payload": {}, "shown": [], "repeat": True}
    try:
        seen = set(seen)
        others = await same_name_leads(user_client, row["business_name"])
        if any(r["id"] not in seen for r in others):
            raise SameName(others)
        index = await imports.KnownIndex.build(api_client, [row])
        entry = imports.decide_row(row, index.match(row), settings, templated=True, ladder=ladder)
        # The reads may have been slow: make sure this press still holds the token.
        claim = await store.renew_hand_entry(token, claim)
        lead, payload = await imports.create_lead(user_client, row, settings, "", entry, ladder_fields=ladder)
    except Exception:
        # Nothing was written, or the CRM's answer was lost. In the second case
        # the next press finds the lead by its name, and asks.
        try:
            await store.free_hand_entry(token, claim)
        except Exception as exc:  # noqa: BLE001 — the claim lapses by itself
            log.warning("a hand entry's token was not freed: %s", exc)
        raise
    match = entry.get("match")
    answer = {"id": lead["id"], "name": payload["businessName"], "status": payload["leadStatus"],
              "level": payload.get("qualificationLevel") or "",
              "match": {"kind": match["kind"], "name": match.get("name") or "", "by": match["by"]} if match else None}
    # The lead first, then its link: a link that fails never makes a second lead.
    try:
        await store.finish_hand_entry(token, lead["id"], answer)
    except Exception as exc:  # noqa: BLE001 — the lead exists; the name check guards a second press
        log.warning("lead %s was entered by hand but its token was not recorded: %s", lead["id"], exc)
    try:
        await imports.link_match(api_client, lead["id"], entry)
    except EspoError as exc:
        log.warning("lead %s is a Duplicate, but its link to the company was not written: %s", lead["id"], exc)
    return {"answer": answer, "payload": payload, "shown": [r["id"] for r in others], "repeat": False,
            "match": match}


def summary(answer: dict[str, Any]) -> str:
    """The history entry's sentence."""
    match = answer.get("match")
    how = (f"Duplicate of the {match['kind']} {match['name']}, by {match['by']}" if match else answer["status"])
    return f"Entered the lead \"{answer['name']}\" by hand ({how})"


def details(done: dict[str, Any]) -> dict[str, Any]:
    """The history entry's details: each field written, the match, and the
    same-name leads the marketer was shown. The row kept for support
    (``importRow``) repeats the fields, so it is left out."""
    return {"fields": {k: {"from": None, "to": v} for k, v in done["payload"].items() if k != "importRow"},
            "match": done.get("match"), "sameNameShown": done["shown"]}
