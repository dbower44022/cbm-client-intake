"""Prove a setting's new value works BEFORE it is stored, and prove the system
still works after.

Doug's ruling, 2026-08-28: *"All settings should be editable, unless a change
would make the system unusable. Then there must be a verification that the
system is still functional."*

The second sentence is the design. The old answer to a dangerous setting was to
hide it, which pushed the risk onto whoever edits the deployment overlay by hand
at 2am with no check at all — a worse place for it. The new answer is that the
system proves the value before accepting it, and proves itself afterwards.

THREE THINGS HAPPEN, IN THIS ORDER
==================================
1. **Pre-flight.** The candidate value is tried for real — a CRM key is used to
   call that CRM and confirm it is one this application can use. A value that
   fails is **refused and never stored**, and the message is the actual error
   rather than "invalid". Each probe claims exactly what it checked and no
   more: the Google one says it cannot see whether delegation was granted.
2. **Post-apply.** Once stored and installed, a functional check runs. If the
   system is no longer working, the change is **reverted automatically** and the
   failure reported.
3. **Confirm-or-revert.** For the few settings that can lock the admin out of
   this page altogether, neither check above can help — the app would be working
   perfectly and simply refusing to let anyone back in. Those changes carry a
   deadline: unless a human confirms the system still works, they revert on
   their own. This is the network-engineer's ``commit confirmed``, and it is the
   only mechanism that survives the operator being locked out.

WHAT A PROBE MUST BE
====================
**Cheap, decisive and read-only.** A probe runs inside a request while an admin
waits. It gets a short timeout and it never writes anything anywhere.

**Honest about not knowing.** A probe that cannot reach the thing it is testing
returns ``UNKNOWN``, never ``OK``. Reporting success for an unverified value is
this codebase's documented failure mode, and it is exactly what a verification
feature must not do. UNKNOWN does not block the save — an unreachable CRM should
not stop an admin fixing a setting during an outage — but it is reported plainly
and the change still gets its confirm-or-revert deadline.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Optional

from core.config import Settings, env_values

log = logging.getLogger("cbm_intake.setup.verify")

# A probe gets this long, total. An admin is waiting on it.
PROBE_TIMEOUT_SECONDS = 12.0

OK = "ok"
FAILED = "failed"
UNKNOWN = "unknown"
NOT_CHECKED = "not_checked"


@dataclass(frozen=True)
class Result:
    outcome: str
    detail: str = ""

    @property
    def blocks_save(self) -> bool:
        """Only an outright failure stops a save.

        UNKNOWN deliberately does not: an admin fixing configuration during an
        outage must not be blocked by the outage. It is reported, and the change
        still gets its confirm-or-revert deadline.
        """
        return self.outcome == FAILED

    def as_dict(self) -> dict[str, Any]:
        return {"outcome": self.outcome, "detail": self.detail}


def _candidate(key: str, value: str) -> Settings:
    """A Settings built from this deployment's values with one key replaced.

    Never mutates the live configuration — the whole point is to try the value
    without adopting it.
    """
    return Settings(**{**env_values(), key: value})


async def _crm_reachable(settings: Settings) -> Result:
    """Can we talk to the CRM these settings describe, as the key they name?"""
    if settings.espo_dry_run:
        return Result(OK, "Dry-run mode: no CRM calls are made, so nothing to check.")
    if not settings.espo_base_url:
        return Result(FAILED, "No CRM address is set.")
    if not settings.espo_api_key:
        return Result(FAILED, "No CRM API key is set.")

    from core.espo import EspoClient, EspoError, EspoTransportError

    client = EspoClient(settings.espo_base_url, settings.espo_api_key, 10)
    # Ask for ONE entity's field definitions rather than the whole metadata
    # document: it is a far smaller response and it proves more. A stranger's
    # EspoCRM would answer a bare connectivity check and then fail on every
    # write, because it has none of this application's entities.
    #
    # Only a TRANSPORT failure (DNS, connect, TLS, timeout) is "unknown" —
    # the one case where we genuinely could not check. Any HTTP answer means
    # the host was reached: a 401/403 is a rejected key, and anything else
    # (a 404 from a website, a 500, a non-JSON body) is an address that is
    # not this application's CRM. Live on crm-test 2026-08-29,
    # https://www.example.com answered 404 to the metadata call and was
    # classed "could not reach", so it was ACCEPTED — and the post-apply
    # check, taking the same branch, did not revert it either.
    try:
        defs = await client.metadata("entityDefs.CEngagement.fields")
    except EspoTransportError as exc:
        return Result(UNKNOWN, f"Could not reach the CRM to check: {exc}")
    except EspoError as exc:
        text = str(exc)
        if "401" in text or "403" in text:
            return Result(
                FAILED, f"The CRM answered but rejected this key: {text}"
            )
        return Result(
            FAILED,
            "That address answered, but it is not a CRM this application can "
            f"use: {text}. Check the address.",
        )
    except Exception as exc:  # noqa: BLE001 — never raise out of a probe
        return Result(UNKNOWN, f"Could not check the CRM: {exc}")

    if not defs:
        return Result(
            FAILED,
            "That address answered, but it is not a CRM this application can "
            "use — it has no CEngagement entity. Check the address.",
        )
    return Result(OK, f"Connected; CEngagement has {len(defs)} fields.")


async def _probe_crm_setting(key: str, value: str) -> Result:
    return await _crm_reachable(_candidate(key, value))


async def _probe_google_service_account(_key: str, value: str) -> Result:
    """Is this a usable service-account key?

    Parses and checks the fields delegation actually needs. It does NOT mint a
    token: that is a network round trip to Google for a credential whose real
    failure mode is the domain-wide-delegation grant, which this cannot see
    either. Claiming more than it checks would be the false-confidence this
    module exists to avoid.
    """
    import json as _json

    if not value.strip():
        return Result(OK, "Cleared — every Google integration will be inert.")
    try:
        data = _json.loads(value)
    except Exception as exc:  # noqa: BLE001
        return Result(FAILED, f"That is not valid JSON: {exc}")
    if not isinstance(data, dict):
        return Result(FAILED, "A service-account key must be a JSON object.")
    missing = [
        f for f in ("type", "client_email", "private_key", "token_uri")
        if not data.get(f)
    ]
    if missing:
        return Result(
            FAILED, f"That JSON is missing {', '.join(missing)} — not a usable key."
        )
    if data.get("type") != "service_account":
        return Result(
            FAILED,
            f"That is a {data.get('type')!r} key, not a service-account key.",
        )
    return Result(
        OK,
        f"A service-account key for {data.get('client_email')}. Whether "
        "domain-wide delegation is granted cannot be checked from here.",
    )


def _probe_nonempty(label: str, min_len: int = 1):
    async def probe(_key: str, value: str) -> Result:
        if len(value.strip()) < min_len:
            return Result(
                FAILED,
                f"{label} must be at least {min_len} characters — a short or empty "
                "value would leave this unprotected.",
            )
        return Result(OK, f"{label} accepted. It is not checked against anything else.")

    return probe


async def _probe_password_min_length(_key: str, value: str) -> Result:
    """``PASSWORD_MIN_LENGTH``: a whole number, 6 or more (Doug, 12-09-26; was 8)."""
    try:
        n = int(value.strip())
    except ValueError:
        return Result(FAILED, "give a whole number of characters, 6 or more.")
    if n < 6:
        return Result(FAILED, "6 characters is the least it may be.")
    if n > 256:
        return Result(FAILED, "256 characters is the most a password may have.")
    return Result(OK, f"A password chosen with a link needs at least {n} characters.")


async def _probe_session_secret(_key: str, value: str) -> Result:
    if len(value.strip()) < 32:
        return Result(
            FAILED,
            "A session secret shorter than 32 characters is not safe — sessions "
            "are signed with it.",
        )
    return Result(
        OK,
        "Accepted. Note this signs every session cookie, so changing it signs "
        "everyone out, including you.",
    )


async def _probe_campaign_list_fields(_key: str, value: str) -> Result:
    """Ruling 63: every field named must exist on its record type in the CRM
    and be of a type a list step can filter on. Read-only."""
    from campaigns import audience

    if not value.strip():
        return Result(OK, "Cleared — list steps use the default fields.")
    parsed = audience.parse_field_setting(value)
    if not parsed:
        return Result(FAILED, "Write it as 'lead: field, field; contact: field' — nothing could be read.")
    unknown = [t for t in parsed if t not in audience.TYPES]
    if unknown:
        return Result(FAILED, f"Unknown record type {', '.join(unknown)} — use "
                              f"{' or '.join(audience.TYPES)}.")
    from core.config import get_settings

    settings = get_settings()
    if settings.espo_dry_run or not settings.espo_api_key:
        return Result(UNKNOWN, "No CRM to check the field names against (dry run).")
    from core.espo import EspoClient, EspoTransportError

    client = EspoClient(settings.espo_base_url, settings.espo_api_key, 10)
    problems = []
    try:
        for t, names in parsed.items():
            for n in names:
                path = await audience.resolve_path(client, audience.TYPES[t]["entity"], n)
                d = (path or {}).get("def")
                if not isinstance(d, dict):
                    problems.append(f"{t}: {n} is not a field in the CRM (or a link on its path is not one a list can follow)")
                elif d.get("type") not in audience.FAMILY_OF_TYPE:
                    problems.append(f"{t}: {n} is a {d.get('type')} field, which a list cannot filter on")
    except EspoTransportError as exc:
        return Result(UNKNOWN, f"Could not reach the CRM to check: {exc}")
    except Exception as exc:  # noqa: BLE001
        return Result(UNKNOWN, f"Could not check the fields: {exc}")
    if problems:
        return Result(FAILED, "; ".join(problems) + ".")
    return Result(OK, "Every field exists in the CRM: " +
                  "; ".join(f"{t} {len(n)}" for t, n in parsed.items()) + ".")


async def _probe_campaign_list_withheld_fields(_key: str, value: str) -> Result:
    """Ruling LF7 (#141): every field named must be a field (or a link) of
    its record type in the CRM. Read-only."""
    from campaigns import audience, list_fields

    if not value.strip():
        return Result(OK, "Cleared — a marketing list withholds no field.")
    parsed = list_fields.parse_withheld(value)
    if not parsed:
        return Result(FAILED, "Write it as 'lead: field, field; contact: field' — nothing could be read.")
    unknown = [t for t in parsed if t not in audience.TYPES]
    if unknown:
        return Result(FAILED, f"Unknown record type {', '.join(unknown)} — use "
                              f"{' or '.join(audience.TYPES)}.")
    from core.config import get_settings

    settings = get_settings()
    if settings.espo_dry_run or not settings.espo_api_key:
        return Result(UNKNOWN, "No CRM to check the field names against (dry run).")
    from core.espo import EspoClient, EspoTransportError

    client = EspoClient(settings.espo_base_url, settings.espo_api_key, 10)
    try:
        problems = await list_fields.check_withheld(client, value)
    except EspoTransportError as exc:
        return Result(UNKNOWN, f"Could not reach the CRM to check: {exc}")
    except Exception as exc:  # noqa: BLE001
        return Result(UNKNOWN, f"Could not check the fields: {exc}")
    if problems:
        return Result(FAILED, "; ".join(problems) + ".")
    return Result(OK, "Every field exists in the CRM and is withheld from marketing lists: " +
                  "; ".join(f"{t} {len(n)}" for t, n in parsed.items()) + ".")


# --- The CRM's own database, read directly and read-only (#141) -------------
# prds/141-list-contact-fields-plan.md, task 1; core/crm_db.py.

_CRM_DB_KEYS = ("crm_db_host", "crm_db_port", "crm_db_name", "crm_db_user", "crm_db_password")


async def _probe_crm_db(key: str, value: str) -> Result:
    """Try the CRM database connection as it would be with this value saved.

    The answers (the plan's three, and the two around them):

    * **connected, encrypted and read-only** — ok;
    * **the user may do more than read** — FAILED, so the value is refused: the
      application only ever holds a database user that can read and nothing
      else. Proven by reading the user's own grants, never by trying a write;
    * **cannot connect**, or the database refused the sign-in — reported in
      plain words and NOT blocking. The five settings are saved one at a
      time: refusing each one because another is still wrong would leave no
      order in which two wrong settings could be put right;
    * a setting still empty — ok, and it says nothing connects yet;
    * a connection that is not encrypted — FAILED.

    No message holds the password: ``core.crm_db`` scrubs every one.
    """
    from core import crm_db
    from core.config import get_settings

    live = get_settings()
    values = {k: getattr(live, k, "") for k in _CRM_DB_KEYS}
    if key == "crm_db_port":
        try:
            port = int(str(value).strip())
        except ValueError:
            return Result(FAILED, "give the port as a whole number, such as 3306.")
        if not 1 <= port <= 65535:
            return Result(FAILED, "a port is a number from 1 to 65535.")
        values[key] = port
    else:
        values[key] = value if key == "crm_db_password" else str(value).strip()

    class _Candidate:
        pass

    candidate = _Candidate()
    for k, v in values.items():
        setattr(candidate, k, v)
    if not str(values[key]).strip():
        return Result(OK, "Cleared. Nothing connects to the CRM's database until the "
                          "address, the name, the user and the password are all set.")
    still_empty = crm_db.missing(candidate)
    if still_empty:
        return Result(OK, "Saved. Nothing connects to the CRM's database yet: still empty: "
                          + ", ".join(still_empty) + ".")
    conn = crm_db.connection(candidate)
    found = await crm_db.probe(conn, seconds=8)
    detail = conn.scrub(found.detail)
    # Written to the web log so a save's verdict can be read afterwards,
    # whatever the page showed (#141). The detail is scrubbed: no password.
    log.info("crm-db probe: setting=%s host=%s port=%s answer=%s detail=%s",
             key, conn.host, conn.port, found.answer, detail)
    if found.answer == crm_db.READ_ONLY:
        return Result(OK, detail)
    if found.answer in (crm_db.CAN_WRITE, crm_db.NOT_ENCRYPTED):
        return Result(FAILED, detail)
    return Result(UNKNOWN, detail + " The value is saved; nothing can be read from the "
                                    "CRM's database until this is put right.")


async def _probe_crm_db_query_seconds(_key: str, value: str) -> Result:
    from core import crm_db

    try:
        n = int(str(value).strip())
    except ValueError:
        return Result(FAILED, "give a whole number of seconds.")
    if not crm_db.MIN_QUERY_SECONDS <= n <= crm_db.MAX_QUERY_SECONDS:
        return Result(FAILED, f"the limit is from {crm_db.MIN_QUERY_SECONDS} to "
                              f"{crm_db.MAX_QUERY_SECONDS} seconds.")
    return Result(OK, f"A query to the CRM's database is stopped after {n} seconds.")


# key -> probe. A setting with no entry here is not verified, which is the
# ordinary case; the tier is what decides whether a probe is REQUIRED.
PROBES: dict[str, Callable[[str, str], Awaitable[Result]]] = {
    "espo_api_key": _probe_crm_setting,
    "espo_base_url": _probe_crm_setting,
    "espo_dry_run": _probe_crm_setting,
    "google_service_account_json": _probe_google_service_account,
    "session_secret": _probe_session_secret,
    "campaign_list_fields": _probe_campaign_list_fields,
    "campaign_list_withheld_fields": _probe_campaign_list_withheld_fields,
    "espo_provision_password": _probe_nonempty("A password", 8),
    "espo_provision_username": _probe_nonempty("A username", 3),
    "password_min_length": _probe_password_min_length,
    # The CRM's own database (#141): each is tried as the connection would be.
    **{key: _probe_crm_db for key in _CRM_DB_KEYS},
    "crm_db_query_seconds": _probe_crm_db_query_seconds,
}


async def probe(key: str, value: str) -> Result:
    """Try ``value`` for ``key``. Never raises, never writes, always bounded."""
    fn = PROBES.get(key)
    if fn is None:
        return Result(NOT_CHECKED, "")
    try:
        return await asyncio.wait_for(fn(key, value), PROBE_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        return Result(
            UNKNOWN,
            f"The check did not finish within {PROBE_TIMEOUT_SECONDS:.0f} seconds.",
        )
    except Exception as exc:  # noqa: BLE001 — a probe must never break a save
        log.warning("probe for %s raised: %s", key, exc)
        return Result(UNKNOWN, f"The check could not be run: {exc}")


async def still_functional(settings: Optional[Settings] = None) -> Result:
    """Is the system still working, right now, with whatever is installed?

    Run AFTER a change has been applied. Deliberately narrow: it asks whether
    the things the application cannot work without are answering, not whether
    every feature is healthy. A broad check would produce false alarms that
    revert good changes, which is worse than no check at all.
    """
    from core.config import get_settings

    settings = settings or get_settings()
    return await _crm_reachable(settings)
