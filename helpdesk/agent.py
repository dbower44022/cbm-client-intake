"""The help agent behind Help's "Ask a question" (UI-STANDARDS.md UI-30;
prds/ui-standards-build-plan.md phase 8, behind UI_HELP).

One agent for every page. It answers from the members' user guides in this
repository: the guides of the application the member is on first, and any
other guide in the list when the question needs it. It reads nothing else,
changes nothing, and answers in UI-27's plain register. The course pages'
"I need help" agent (courses/helpagent.py) keeps its own tools for a course
step; this one is the general help.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

log = logging.getLogger("cbm_intake.helpdesk")
ROOT = Path(__file__).resolve().parents[1]

MAX_TURNS = 8
MAX_TOOL_CALLS = 8
COST_CEILING = 0.75
TIME_LIMIT_S = 60.0
GUIDE_MAX = 60_000
QUESTION_MAX = 1_000

#: The members' guides the agent may read. Staff runbooks and CRM build
#: notes are deliberately not here: a member never needs them.
GUIDES: dict[str, str] = {
    "my-settings.md": "My Settings: a member's own settings",
    "home-reminders-guide.md": "The home page's Reminders",
    "mentor-administration.md": "Mentor Administration",
    "user-administration.md": "User Administration (CRM administrators)",
    "mentor-directory.md": "The Mentors directory and a mentor's profile page",
    "email-management.md": "Email in the applications",
    "client-record.md": "A client's record: where a phone number or an email address is shown, and how to correct it",
    "email-template-review.md": "Reviewing an email template before it is released: drafts, the Discussion, approval",
    "shared-email-templates.md": "The network's shared email templates in this chapter, and making a local version",
    "communications-tab.md": "The Communications tab on a client, partner or funder record",
    "submission-admin.md": "Submission Admin",
    "analytics-guide.md": "Analytics",
    "event-administration.md": "Event Administration",
    "training-courses.md": "Training courses",
    "business-evaluation-guide.md": "Business Evaluation and feedback surveys",
    "server-administration.md": "Server Administration",
    "ambassador-program.md": "The Ambassador Program",
    "address-paste.md": "Pasting a whole address",
    "chapter-news.md": "Chapter News",
    "resources-guide.md": "Resources: finding, opening and suggesting guides, templates and videos",
}


async def _has_resources(settings: Any) -> bool:
    from resources.service import offered  # the home page entry's own check

    return await offered(settings)


async def _reviews_templates(settings: Any) -> bool:
    return bool(settings.email_template_editor and settings.template_review)


async def _shares_templates(settings: Any) -> bool:
    return bool(settings.email_template_editor and settings.templates_from_central)


#: The guides only some chapters may read, each with the check that says
#: whether this chapter has the application. Off, the agent never hears of the
#: guide, so it cannot describe screens the member does not have.
NEEDS: dict[str, Callable[[Any], Awaitable[bool]]] = {
    "resources-guide.md": _has_resources,
    "email-template-review.md": _reviews_templates,
    "shared-email-templates.md": _shares_templates,
}
#: What the agent may read when nobody has asked :func:`guides_here`.
EVERYWHERE = frozenset(GUIDES) - frozenset(NEEDS)


async def guides_here(settings: Any) -> frozenset[str]:
    """The guides the agent may read on this chapter's system."""
    return EVERYWHERE | {name for name, has in NEEDS.items() if await has(settings)}

#: Which guides go with which application (the first part of the address).
APP_GUIDES: dict[str, tuple[str, ...]] = {
    "": ("my-settings.md", "home-reminders-guide.md", "chapter-news.md", "training-courses.md"),
    # The email template editor is a page of /shared/.
    "shared": ("email-management.md", "email-template-review.md", "shared-email-templates.md"),
    "mentoradmin": ("mentor-administration.md",),
    "users": ("user-administration.md",),
    "directory": ("mentor-directory.md", "address-paste.md"),
    "mentorsessions": ("client-record.md", "communications-tab.md", "email-management.md", "business-evaluation-guide.md"),
    "partnersessions": ("communications-tab.md", "email-management.md"),
    "sponsorsessions": ("communications-tab.md", "email-management.md"),
    "ops": ("submission-admin.md", "email-template-review.md"),
    "analytics": ("analytics-guide.md",),
    "events": ("event-administration.md", "email-template-review.md"),
    "courses": ("training-courses.md",),
    "mysettings": ("my-settings.md",),
    "servers": ("server-administration.md",),
    "ambassador": ("ambassador-program.md",),
    "myemail": ("email-management.md",),
    "resources": ("resources-guide.md",),
}

SYSTEM = (
    "You are the help assistant inside a business mentoring organisation's staff and mentor "
    "applications. Members are mentors and staff, many of them older and not technical. "
    "Answer the member's question about the page they are on, using only the user guides "
    "you are given or can read with read_guide. Name buttons, tabs and fields exactly as the "
    "guides name them, in bold. Write in plain, complete sentences of ordinary length, one "
    "idea each, with the answer first; put steps as a numbered list, one action per step. "
    "Never use filler, cheerleading, apologies, marketing words, exclamation marks or emoji. "
    "If the guides do not answer the question, say so plainly and suggest asking a staff "
    "administrator; never guess how a screen works. You cannot see or change the member's "
    "records."
)


def guides_for(path: str, here: frozenset[str] = EVERYWHERE) -> tuple[str, ...]:
    app = (path or "/").strip("/").split("/")[0]
    names = APP_GUIDES.get(app, APP_GUIDES[""])
    return tuple(n for n in names if n in here and (ROOT / n).is_file())


def read_guide(name: str, here: frozenset[str] = EVERYWHERE) -> str:
    if name not in here:
        return "That guide is not in the list."
    path = ROOT / name
    if not path.is_file():
        return "That guide is not available."
    return path.read_text(encoding="utf-8")[:GUIDE_MAX]


def tools(here: frozenset[str] = EVERYWHERE) -> list[dict[str, Any]]:
    return [{
        "name": "read_guide",
        "description": "Read one of the members' user guides, by its file name from the list.",
        "input_schema": {"type": "object", "properties": {"name": {"type": "string", "enum": sorted(here)}},
                         "required": ["name"]},
    }]


@dataclass
class Outcome:
    answer: str = ""
    error: str = ""
    cost: float = 0.0


def opening(path: str, app_name: str, question: str, here: frozenset[str] = EVERYWHERE) -> str:
    first = guides_for(path, here)
    shown = "\n\n".join(f'<guide name="{n}">\n{read_guide(n, here)}\n</guide>' for n in first)
    others = "\n".join(f"- {n}: {d}" for n, d in GUIDES.items() if n in here and n not in first)
    return (f"The member is on {app_name or 'a page'} ({path}).\n\n"
            f"The guides for this application:\n{shown or '(none)'}\n\n"
            f"Other guides you may read with read_guide:\n{others}\n\n"
            f"The member's question:\n<question>\n{question[:QUESTION_MAX]}\n</question>")


Send = Callable[[Any, dict[str, Any]], Awaitable[Any]]


async def _send(client: Any, kwargs: dict[str, Any]) -> Any:
    return await client.messages.create(**kwargs)


async def answer(client: Any, path: str, app_name: str, question: str, *, model: str,
                 send: Optional[Send] = None, here: frozenset[str] = EVERYWHERE) -> Outcome:
    """Answer one question from the guides in ``here`` (:func:`guides_here`).
    Never raises for an API problem."""
    from enrichment.research import usage_cost
    from integrations.diagnosis import _block_dict

    send = send or _send
    messages: list[dict[str, Any]] = [{"role": "user", "content": opening(path, app_name, question, here)}]
    total, calls, started = 0.0, 0, time.monotonic()
    for _ in range(MAX_TURNS):
        left = TIME_LIMIT_S - (time.monotonic() - started)
        if left <= 5:
            return Outcome("", "Help took too long to answer.", total)
        kwargs = dict(model=model, max_tokens=2000,
                      system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
                      tools=tools(here), messages=list(messages))
        try:
            resp = await asyncio.wait_for(send(client, kwargs), timeout=left)
        except asyncio.TimeoutError:
            return Outcome("", "Help took too long to answer.", total)
        except Exception as exc:  # noqa: BLE001
            log.warning("help agent: the call failed: %s", exc)
            return Outcome("", f"{type(exc).__name__}", total)
        total += usage_cost(getattr(resp, "usage", None), getattr(resp, "model", None) or model)[0]
        content = list(getattr(resp, "content", None) or [])
        messages.append({"role": "assistant", "content": [_block_dict(b) for b in content]})
        results = []
        for block in content:
            if getattr(block, "type", None) != "tool_use":
                continue
            calls += 1
            args = block.input if isinstance(block.input, dict) else json.loads(block.input or "{}")
            text = ("The tool-call limit is reached. Answer now." if calls > MAX_TOOL_CALLS
                    else read_guide(str(args.get("name") or ""), here))
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": text})
        if total > COST_CEILING:
            return Outcome("", "Help stopped: the answer was costing too much.", total)
        if results:
            messages.append({"role": "user", "content": results})
            continue
        text = "\n".join(getattr(b, "text", "") for b in content if getattr(b, "type", None) == "text").strip()
        if text:
            return Outcome(text, "", total)
        break
    return Outcome("", "Help finished without an answer.", total)
