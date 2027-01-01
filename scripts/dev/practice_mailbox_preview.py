"""A local copy of the practice mailbox (#156).

Serves the real application with the page's settings on, no CRM and no
database, over an invented Google mailbox held in memory
(``tests/practice_gmail.py``). What may be read, who may be written to and how
an email is cleaned are the application's own code. No email is ever sent, and
everything is forgotten when it stops. A message to the chapter's shared
mailbox is answered by an invented member of staff after ten seconds.

Start it (from the repository root)::

    uv run python scripts/dev/practice_mailbox_preview.py

It prints its link, which signs you in as an invented Mark Marketing.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from email.utils import parseaddr
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

PORT = 9074
DOMAIN = "training.example.org"
BOX, INFO = f"practice@{DOMAIN}", "info@chapter.example"
# Set before the application is imported, and over anything a .env file holds.
os.environ.update(
    SESSION_SECRET="local-copy-only", ESPO_DRY_RUN="true", DATABASE_URL="", SESSION_COOKIE_SECURE="false",
    SETTINGS_OVERRIDES="false", ENV_LABEL="Local copy",
    PRACTICE_MAIL="true", PRACTICE_MAILBOX=BOX, SANDBOX_ADDRESS_DOMAIN="bma.test", OPS_MAILBOX=INFO,
    MENTOR_EMAIL_DOMAIN="chapter.example", COMMS_INTERNAL_DOMAINS="chapter.example",
    HOME_V2="true", UI_LOOK="true", UI_POPUPS="true", UI_HEADER="true", UI_GRIDS="true", MEMBER_SETTINGS="true")

import uvicorn  # noqa: E402
from fastapi import Request  # noqa: E402
from fastapi.responses import HTMLResponse, RedirectResponse  # noqa: E402

import comms.service  # noqa: E402
from assignments.auth import set_session  # noqa: E402
from core.app import create_app  # noqa: E402
from forms import ALL_SPECS  # noqa: E402
from tests.practice_gmail import FakeGmail, raw  # noqa: E402

TEN = ["Hannah Harbor", "Ben Birchwood", "Stella Steelyard", "Lorenzo Lorain"]


def messages(base: str) -> list[dict]:
    out = []
    for n, name in enumerate(TEN):
        address = f"{name.lower().replace(' ', '.')}@{DOMAIN}"
        out.append(raw(f"cc{n}", thread="tcc", sender="Business Mentors <news@mailer.example>", to=f"{name} <{address}>",
                       subject="AB Practice: spring workshops", ago=7200 - n, html=(
            '<table width="100%" bgcolor="#eef2f6"><tr><td align="center"><table width="560" bgcolor="#ffffff" cellpadding="24"><tr><td>'
            '<h1 style="color:#17375e;font-family:Georgia">Spring workshops</h1>'
            f'<p>Our spring workshops are open for registration. See what is on and save your seat.</p>'
            f'<p><a href="{base}/preview-link" style="background:#b97a00;color:#fff;padding:12px 20px;text-decoration:none">See the spring workshops</a></p>'
            '<script>document.body.innerHTML="A script ran"</script>'
            '<p style="font-size:12px;color:#666">100 Main Street, Cleveland, OH 44113</p></td></tr></table></td></tr></table>')))
    out.append(raw("r1", sender=f"Business Mentors <{INFO}>", to=f"Riley Asker JS <riley.js@{DOMAIN}>", ago=1500,
                   subject="Your question to us", text="Dear Riley,\n\nThank you for asking about mentoring.\n\nIt is free."))
    out.append(raw("r2", sender=f"Business Mentors <{INFO}>", to=f"riley.ab@{DOMAIN}", ago=900,
                   subject="Your question to us", text="Dear Riley,\n\nThis one belongs to another trainee, AB."))
    out.append(raw("s1", sender="Chapter Events <events@mailer.example>", to=f"walkup.js@{DOMAIN}", ago=5000,
                   subject="You are registered: Cash flow basics", text="Your seat is saved.", labels=("SPAM",)))
    out.append(raw("g1", sender="Google <no-reply@accounts.google.com>", to=BOX, subject="Security alert", text="NEVER SHOWN"))
    out.append(raw("old", sender=f"Business Mentors <{INFO}>", to=f"riley.js@{DOMAIN}", subject="Eight days old", text="NEVER SHOWN", ago=8 * 86400))
    return out


class Preview(FakeGmail):
    async def send(self, mime, thread_id=None):
        done = await super().send(mime, thread_id)
        if mime["To"] == INFO:
            async def answer():
                await asyncio.sleep(10)
                name, address = parseaddr(mime["Reply-To"])
                self.messages.append(raw(f"a{time.time_ns()}", thread=done["threadId"], sender=f"Business Mentors <{INFO}>",
                                         to=f"{name} <{address}>", subject=f"Re: {mime['Subject'].removeprefix('Re: ')}", ago=0,
                                         text="Yes, our workshops are open to everyone. The spring programme is on our website."))
            self.task = asyncio.create_task(answer())
        return done


def build(port: int):
    box = Preview(BOX, messages(f"http://localhost:{port}"))

    async def open_(settings, mailbox):
        assert mailbox == BOX
        return box

    comms.service.gmail_for_shared_mailbox = open_
    app = create_app(ALL_SPECS)

    async def enter(request: Request):
        set_session(request, {"userId": "u-mark", "userName": "mark.marketing", "name": "Mark Marketing", "isAdmin": False,
                              "teams": ["Marketing Admin Team"], "token": "local", "emailAddress": "mark.marketing@bma.test"})
        return RedirectResponse("/practicemail/")

    async def link():
        return HTMLResponse("<h1>The workshops page</h1><p>The link opened in its own tab. This stands in for the real page.</p>")

    # Ahead of the application's own one-part addresses, which catch every name.
    for path, fn in (("/practice-mailbox-preview", enter), ("/preview-link", link)):
        app.add_api_route(path, fn, methods=["GET"])
        app.router.routes.insert(0, app.router.routes.pop())
    return app


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--port", type=int, default=PORT)
    port = args.parse_args().port
    print(f"http://localhost:{port}/practice-mailbox-preview", flush=True)
    uvicorn.run(build(port), host="127.0.0.1", port=port, log_level="warning")
