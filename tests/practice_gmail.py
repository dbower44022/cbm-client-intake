"""An invented Google mailbox held in memory, for the practice mailbox's tests
and its local copy (#156). It treats a message as Google does: the From address
becomes the mailbox's own, and the Reply-To stays. ``routed`` is the address
Google's routing rule passed the message on from (X-Gm-Original-To)."""

from __future__ import annotations

import base64
import re
import time
from email.utils import getaddresses, parseaddr
from typing import Any, Optional

from core.gmail import MessageGoneError


def raw(mid: str, *, sender: str, to: str, subject: str, text: str = "", html: str = "", thread: str = "",
        reply_to: str = "", ago: float = 60, labels: tuple[str, ...] = ("INBOX",),
        cc: str = "", bcc: str = "", routed: str = "") -> dict[str, Any]:
    def part(kind: str, body: str) -> dict[str, Any]:
        return {"mimeType": kind, "body": {"data": base64.urlsafe_b64encode(body.encode()).decode()}}

    headers = {"From": sender, "To": to, "Subject": subject, "Message-ID": f"<{mid}@example>", "Reply-To": reply_to,
               "Cc": cc, "Bcc": bcc, "X-Gm-Original-To": routed}
    return {"id": mid, "threadId": thread or f"t{mid}", "labelIds": list(labels),
            "internalDate": str(int((time.time() - ago) * 1000)), "snippet": (text or re.sub("<[^>]+>", " ", html))[:120],
            "payload": {"mimeType": "multipart/alternative",
                        "headers": [{"name": k, "value": v} for k, v in headers.items() if v],
                        "parts": [*([part("text/plain", text)] if text else []), *([part("text/html", html)] if html else [])]}}


class FakeGmail:
    """One mailbox; ``opened_as`` is the address Google says it opened."""

    def __init__(self, mailbox: str, messages: Optional[list[dict[str, Any]]] = None, opened_as: str = "") -> None:
        self.mailbox, self.messages, self.opened_as = mailbox, messages if messages is not None else [], opened_as or mailbox
        self.sent: list[tuple[Any, Optional[str]]] = []
        self.calls: list[str] = []

    async def aclose(self) -> None:
        self.calls.append("close")

    async def profile(self) -> dict[str, Any]:
        self.calls.append("profile")
        return {"emailAddress": self.opened_as}

    async def list_messages(self, query, page_token=None, max_results=100, *, include_spam=False):
        self.calls.append(f"list {query}")
        start = int(page_token or 0)
        newest = sorted(self.messages, key=lambda m: -int(m["internalDate"]))
        out: dict[str, Any] = {"messages": [{"id": m["id"], "threadId": m["threadId"]} for m in newest[start:start + max_results]]}
        if len(newest) > start + max_results:
            out["nextPageToken"] = str(start + max_results)
        return out

    async def get_message(self, mid):
        self.calls.append(f"get {mid}")
        for m in self.messages:
            if m["id"] == mid:
                return m
        raise MessageGoneError("gone")

    get_message_headers = get_message

    async def get_thread(self, tid, *, headers_only=False):
        self.calls.append(f"thread {tid}")
        found = [m for m in self.messages if m["threadId"] == tid]
        if not found:
            raise MessageGoneError("gone")
        return {"id": tid, "messages": found}

    async def send(self, mime, thread_id=None):
        self.sent.append((mime, thread_id))
        mid = f"s{len(self.messages)}"
        name = parseaddr(mime["From"])[0]
        m = raw(mid, sender=f"{name} <{self.mailbox}>", to=mime["To"], subject=mime["Subject"], ago=0,
                text=mime.get_content() if not mime.is_multipart() else "", reply_to=mime["Reply-To"] or "",
                thread=thread_id or "", labels=("SENT",))
        self.messages.append(m)
        return {"id": mid, "threadId": m["threadId"]}


def recipients(mime) -> list[str]:
    return [a for _, a in getaddresses([v for h in ("To", "Cc", "Bcc") for v in mime.get_all(h) or []])]
