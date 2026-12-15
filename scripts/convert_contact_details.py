"""The one-time conversion to Contact Detail — ``CContactDetail`` (#136).

prds/136-contact-details-plan.md, ruling CD6 and "The nightly check, and the
conversion". For every contact it creates one Contact Detail entry for every
email, phone, postal address and company the contact holds today, and one for
every contact of every partner, funder and client engagement, each with its
**start date not known**. A company link already marked inactive becomes an
ended entry whose end date is the day of the conversion, with the note "End
date not known".

**It creates Contact Detail records only. It changes no Contact**, no company
and no record, and it ends, re-marks and deletes nothing: where an entry
already exists and differs from the CRM, the difference is counted and left
for the nightly check. **A second run creates nothing.**

A dry run unless ``--apply`` is given. It uses the same code as the nightly
check (``core/contact_details_check.py``, mode ``convert``). Needs an
Admin-type login, read by ``scripts/run_with_admin.py`` (never sourced)::

    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py           # dry run
    PYTHONPATH=. uv run python scripts/run_with_admin.py --env ~/.config/cbm-bma/bma.env scripts/convert_contact_details.py --apply   # apply

``--list`` prints every entry, contact by contact (the dry run otherwise
prints the first 40 contacts). Run after ``scripts/plans/contact-detail.json``
and ``scripts/migrate_contact_detail_roles.py``. Order: the Business Mentors
Association's CRM first; Doug reviews the dry run's numbers and gives his go
before ``--apply``. Not crm-test. Handoff: ``contact-detail-crm-handoff.md``.
"""

from __future__ import annotations

import asyncio
import os
import sys
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import contact_details as cd  # noqa: E402
from core import contact_details_check as check  # noqa: E402

_SHOWN = 40
_KIND_WORDS = (
    (cd.KIND_EMAIL, "Email addresses"),
    (cd.KIND_PHONE, "Phone numbers"),
    (cd.KIND_ADDRESS, "Postal addresses"),
    (cd.KIND_COMPANY, "Companies (links, active and inactive)"),
    (cd.KIND_RECORD, "Record contacts (partners, funders, engagements)"),
)


def numbers(report: check.Report) -> list[str]:
    """The table Doug reviews: per kind, what the CRM holds, the entries
    already there, and the entries this run creates (or would)."""
    done = report.applied
    head = f"{'':50}{'in the CRM':>12}{'entries now':>13}{('created' if done else 'to create'):>11}"
    out = [head]
    total = [0, 0, 0]
    for kind, words in _KIND_WORDS:
        made = sum(1 for o in report.ops if o.action == check.START and o.kind == kind
                   and not o.left and not o.error)
        row = (report.builtin.get(kind, 0), report.existing.get(kind, 0), made)
        total = [a + b for a, b in zip(total, row)]
        out.append(f"{words:50}{row[0]:>12}{row[1]:>13}{row[2]:>11}")
    out.append(f"{'Total':50}{total[0]:>12}{total[1]:>13}{total[2]:>11}")
    ended = sum(1 for o in report.ops if o.action == check.START and o.payload.get("endDate")
                and not o.error)
    out.append("")
    out.append(f"Contacts read: {report.contacts}. Partner, funder and engagement records read: {report.records}.")
    out.append(f"Contacts that {'got' if done else 'would get'} at least one entry: "
               f"{len(report.changed_contacts())}.")
    out.append(f"Of the entries {'created' if done else 'to create'}, recorded as already ended "
               f"(an inactive company link, end date not known): {ended}.")
    out.append(f"Differences seen and left for the nightly check (nothing is ended or re-marked "
               f"by the conversion): {report.left}.")
    out.append(f"Errors: {len(report.errors)}.")
    return out


async def convert(client: Any, *, apply: bool, show_all: bool = False) -> int:
    """Run the conversion with ``client`` and print its report. Returns the
    exit code: 0 clean, 1 with errors, 2 where it cannot run."""
    try:
        report = await check.run(client, mode=check.MODE_CONVERT, apply=apply)
    except cd.ContactDetailsUnavailable:
        print(f"{cd.ENTITY} does not exist on this CRM - apply scripts/plans/contact-detail.json first.",
              file=sys.stderr)
        return 2
    print("\n".join(numbers(report)))
    lines = report.lines()
    body = [ln for ln in lines if not ln.startswith("Error: ")]
    if body:
        print(f"\n{'CREATED' if apply else 'WOULD CREATE'}, contact by contact"
              + ("" if show_all or len(body) <= _SHOWN else f" (the first {_SHOWN} of {len(body)}; --list shows all)")
              + ":")
        for line in body if show_all else body[:_SHOWN]:
            print(f"  - {line}")
    if report.errors:
        print("\nERRORS:")
        for err in sorted(report.errors):
            print(f"  ! {err}")
    print()
    if not apply:
        print("Dry run only. Nothing was changed. Re-run with --apply to create these entries.")
    else:
        print("Applied. Run the dry run again: it should plan to create nothing.")
    return 1 if report.errors else 0


async def main() -> int:
    from assignments.auth import login_token
    from core.espo import EspoClient

    apply = "--apply" in sys.argv
    base = (os.environ.get("ESPO_ADMIN_BASE") or os.environ.get("ADMIN_BASE", "")).rstrip("/")
    user = os.environ.get("ESPO_ADMIN_USER") or os.environ.get("ADMIN_USER", "")
    password = os.environ.get("ESPO_ADMIN_PASS") or os.environ.get("ADMIN_PASS", "")
    if not (base and user and password):
        print("Set ESPO_ADMIN_BASE, ESPO_ADMIN_USER, ESPO_ADMIN_PASS (scripts/run_with_admin.py does).",
              file=sys.stderr)
        return 2
    name, token = await login_token(base, user, password, 30)
    client = EspoClient.for_user_token(base, name, token)
    profile = (await client.app_user()).get("user", {})
    if profile.get("type") != "admin":
        print(f"{user} is type={profile.get('type')} - the conversion reads every contact and "
              "needs an Admin-type account.", file=sys.stderr)
        return 2
    print(f"CRM:  {base}\nUser: {name} (type={profile.get('type')})")
    print(f"Mode: {'APPLY' if apply else 'DRY RUN - nothing will change'}\n")
    return await convert(client, apply=apply, show_all="--list" in sys.argv)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
