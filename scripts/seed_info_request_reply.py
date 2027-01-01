"""Create the ready-made answer to an information request, the email template
``InfoRequestReply``, in a chapter's CRM (#157). Dry run by default; it creates
one template, once, and never changes one that is there, so the chapter's own
wording survives every run.

Submission Admin's *Email the submitter* starts from this template (the setting
*Canned reply template*). Without it the message opens empty, with no warning.

    # dry run: says what it would do, changes nothing
    PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/seed_info_request_reply.py

    # create it
    PYTHONPATH=. uv run python scripts/run_with_admin.py scripts/seed_info_request_reply.py --apply

Another chapter's CRM: ``scripts/run_with_admin.py --env <its credential file>``.
The nightly reset of a training system keeps email templates.

``{Person.firstName}`` is filled in by the CRM from the recipient's address.
There is no sign-off line: the message goes out in the chapter's own name.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

sys.path.insert(0, ".")

from core.config import Settings  # noqa: E402

#: The name Submission Admin looks for unless a chapter's setting says otherwise.
TEMPLATE: str = Settings.model_fields["ops_reply_template"].default
NAME_FIELD = "{Person.firstName}"
SUBJECT = "Thank you for your question"
BODY = (
    f"<p>Hello {NAME_FIELD},</p>"
    "<p>Thank you for getting in touch with us.</p>"
    "<p>We offer free, confidential mentoring to small business owners and nonprofit leaders. Our mentors are "
    "experienced business people who give their time. To ask for one, fill in the form Request a Mentor on our "
    "website, and we will look for a good match.</p>"
    "<p>We also run free workshops and webinars. They are listed on our website, where you can save a seat.</p>"
    "<p>If you asked about something else, or want to tell us more, reply to this email. One of us reads every "
    "answer.</p>"
)


async def seed(client: Any, *, apply: bool) -> str:
    """Create the template if it is missing, and read it back. Answers what was done, in words."""
    rows = (await client.list("EmailTemplate", where=[{"type": "equals", "attribute": "name", "value": TEMPLATE}],
                              select="id,name", max_size=2)).get("list") or []
    if rows:
        return f"= {TEMPLATE}: exists (id {rows[0]['id']}), untouched."
    if not apply:
        return (f"+ {TEMPLATE}: would create it.\n  Subject: {SUBJECT}\n  Body: {BODY}\n"
                "Dry run only. Add --apply to create it.")
    made = await client.create("EmailTemplate", {"name": TEMPLATE, "subject": SUBJECT, "body": BODY,
                                                 "isHtml": True, "oneOff": False})
    back = await client.get("EmailTemplate", made["id"], select="name,body")
    if back.get("name") != TEMPLATE or NAME_FIELD not in (back.get("body") or ""):
        raise SystemExit(f"The template was created (id {made['id']}) but reads back wrong. Look at it in the CRM.")
    return f"+ {TEMPLATE}: created (id {made['id']}) and read back."


async def main() -> int:
    from scripts.espo_admin import connect, load_env

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--apply", action="store_true", help="create the template")
    args = ap.parse_args()
    env = load_env()
    client, profile = await connect(env)
    try:
        print(f"CRM:  {env.get('ESPO_ADMIN_BASE')}")
        print(f"User: {profile.get('userName')} (type={profile.get('type')})")
        print(f"Mode: {'APPLY' if args.apply else 'DRY RUN, nothing will change'}\n")
        print(await seed(client, apply=args.apply))
        return 0
    finally:
        close = getattr(client, "aclose", None)
        if close is not None:
            await close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
