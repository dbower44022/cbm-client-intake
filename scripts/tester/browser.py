#!/usr/bin/env python3
"""The tester's own browser (#144, ruling TR2; ``prds/144-tester-role-plan.md``).

A background Chromium, driven by Playwright, signed in as one training
sign-in. Each command below is one step, sent to that background browser over
a local socket; run them from the repository folder:

    uv run python scripts/tester/browser.py start --as joe.mentor@bma.test
    uv run python scripts/tester/browser.py open /mentorsessions
    uv run python scripts/tester/browser.py click "Save"
    uv run python scripts/tester/browser.py click "Acme Partners" --role link
    uv run python scripts/tester/browser.py fill "Subject" "A test note"
    uv run python scripts/tester/browser.py choose "Status" "Completed"
    uv run python scripts/tester/browser.py wait "Saved"
    uv run python scripts/tester/browser.py press Escape
    uv run python scripts/tester/browser.py scroll "Login faults" --to end
    uv run python scripts/tester/browser.py attrs "Save"
    uv run python scripts/tester/browser.py width 900
    uv run python scripts/tester/browser.py drag "Resize the Name column" --by 120
    uv run python scripts/tester/browser.py text
    uv run python scripts/tester/browser.py shot home-page
    uv run python scripts/tester/browser.py as kitty.cat@bma.test
    uv run python scripts/tester/browser.py status
    uv run python scripts/tester/browser.py stop

``start`` takes ``--headed`` (a visible window, for Doug to watch) and
``--base-url http://localhost:8000`` (a local copy); the default is the
Association's applications. ``click`` and ``fill`` take ``--nth N`` when more
than one thing on the page matches; ``shot`` takes ``--full`` for the whole
page. ``click`` and ``attrs`` take ``--role`` (button, link, tab, menuitem,
option, field or text) to look for that kind of thing only; without it buttons
are tried first, then links, tabs, menu items, options, fields and text.

``click`` brings its target into view and lets the page hear that scroll before
pressing (the application's menus close on any scroll). A button that opens a
menu (``aria-haspopup`` or ``aria-expanded``) is checked afterwards: the answer
says ``menuOpen``, and when the first press left the menu shut the button is
pressed once more and ``retried`` says so. Screenshots go to ``~/.cache/cbm-tester/shots/``.

``press`` takes a Playwright key name (``Escape``, ``Enter``, ``Tab``,
``Shift+Tab``, ``ArrowDown``) and presses it on whatever has the focus.
``scroll`` takes a scrolling part of the page named as ``click`` names things
(or the thing inside it: the nearest part that scrolls is used), or ``page``;
``--by N`` scrolls N pixels (negative goes up), ``--to end`` or ``--to top``
goes all the way, and neither scrolls one screenful. It reports the page's
``scrollY`` and the part's ``scrollTop`` afterwards. ``attrs`` reports how a
button, link or field is drawn and whether it can act: its tag, ``disabled``,
``aria-disabled``, ``hidden``, and its computed opacity, cursor and
pointer-events; never a value or what was typed in it. ``scroll`` and
``attrs`` take ``--nth`` too.

``width`` sets the page's width in pixels (320 to 3840; the height stays at
900) and reports the width the page then sees; it lasts until ``stop``, a
change of sign-in included. ``drag`` presses the mouse on a thing named as
``click`` names it (``--nth``), moves in ``--steps`` (10) small moves and lets
go: ``--by N`` pixels to the right (negative goes left; ``--dy N`` down), or
``--to <thing>`` onto another thing (``--to-nth``). A grid column's edge is
named by its label, "Resize the <heading> column". The answer gives the points
pressed and let go, and, when the thing is in a column heading, the heading's
width before and after.

A click that opens a new tab moves the tester into that tab: the step's
answer says ``newTab`` with its address and ``previousTab`` with the one it
left, and every later step acts in the new tab. The previous tab stays open
but is no longer reached; ``open`` the previous address to go back.

Guards (the plan's "Guards"):

- the password is read through ``credentials.py`` inside the background
  browser and typed into the sign-in page's password box there; no command
  prints, logs or returns it, and ``start`` and ``as`` report only the name
  the application shows for the account;
- ``fill`` refuses any password box, and any value that is a stored password;
  ``press`` refuses every key but Tab, Shift+Tab and Escape while a password
  box has the focus, so no key is ever typed into one;
- every address but the Association's applications and a local copy is
  refused, both as a command's argument and as a page's own navigation;
- the signed-in state lives only in the background browser's memory and in
  ``~/.cache/cbm-tester/session/`` (mode 700; the browser's temporary profile
  is put there too), which ``stop`` deletes. A background browser left alone
  for ``--idle-minutes`` (60) stops itself the same way.

``CBM_TESTER_HOME`` names another folder than ``~/.cache/cbm-tester``; the
tests use it.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.tester import credentials as creds  # noqa: E402

ENV_HOME = "CBM_TESTER_HOME"
START_TIMEOUT = 120.0     # seconds for the browser to start and sign in
STEP_TIMEOUT = 180.0      # seconds a client waits for one step
FIND_TIMEOUT_MS = 10_000  # how long a step waits for its target to appear


class ToolError(Exception):
    """A step that cannot be done; the message is shown to the tester."""


# --- folders ------------------------------------------------------------------

def tester_home() -> Path:
    named = os.environ.get(ENV_HOME, "").strip()
    return Path(named).expanduser() if named else Path.home() / ".cache" / "cbm-tester"


def session_dir() -> Path:
    """The signed-in state's folder; ``stop`` deletes it."""
    return tester_home() / "session"


def shots_dir() -> Path:
    return tester_home() / "shots"


def _sock_path() -> Path:
    return session_dir() / "browser.sock"


def _pid_path() -> Path:
    return session_dir() / "browser.pid"


def _private_dir(path: Path) -> Path:
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


# --- the guards (pure, so the tests can reach them) ----------------------------

def is_password_box(info: dict[str, Any], label: str = "") -> bool:
    """True when a field is, or is named as, a password box.

    ``info`` is the field's tag, type, name, id and autocomplete, read from the
    page. The sign-in box's Show button turns a password box into a text box,
    so the name, id and autocomplete are checked as well as the type."""
    words = " ".join(str(info.get(k) or "") for k in ("type", "name", "id", "autocomplete"))
    words = (words + " " + (label or "")).lower()
    return (str(info.get("type") or "").lower() == "password"
            or "password" in words or "passwd" in words)


def target_url(base: str, where: str) -> str:
    """The address ``open`` goes to: a path on the signed-in system, or a whole
    address that passes :func:`credentials.check_address`."""
    where = (where or "").strip()
    if not where:
        raise ToolError("Name a page to open, such as /mentorsessions.")
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", where) or where.startswith("//"):
        try:
            return creds.check_address(where)
        except creds.AddressError as exc:
            raise ToolError(str(exc)) from None
    return base + (where if where.startswith("/") else "/" + where)


def _allowed(url: str) -> bool:
    if url.startswith(("about:", "data:", "blob:")):
        return True
    try:
        creds.check_address(url)
        return True
    except creds.AddressError:
        return False


# --- the background browser ----------------------------------------------------

class Server:
    """One Chromium, one signed-in page; one step at a time."""

    def __init__(self, base: str, headed: bool, idle_minutes: float) -> None:
        from playwright.sync_api import sync_playwright

        self.base = base
        self.idle = idle_minutes * 60
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=not headed)
        self.viewport = {"width": 1440, "height": 900}   # ``width`` changes it
        self._context = None
        self.page = None
        self.signed_in_as = ""
        self.name_shown = ""
        self.dialogs: list[str] = []
        self.blocked: list[str] = []
        self._opened: list[Any] = []     # tabs a page opened since the last step
        self._hidden: set[str] = set()   # passwords typed this run, kept out of every answer

    # -- helpers
    def redact(self, obj: Any) -> Any:
        """``obj`` with every password typed this run replaced, at any depth."""
        if isinstance(obj, str):
            for value in self._hidden:
                if value:
                    obj = obj.replace(value, creds.Secret.PLACEHOLDER)
            return obj
        if isinstance(obj, dict):
            return {k: self.redact(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [self.redact(v) for v in obj]
        return obj

    def _guard(self, route, request) -> None:
        if request.is_navigation_request() and not _allowed(request.url):
            self.blocked.append(request.url)
            route.abort("blockedbyclient")
            return
        route.continue_()

    def _dialog(self, dialog) -> None:
        self.dialogs.append(f"{dialog.type}: {dialog.message}")
        dialog.dismiss()

    def _new_tab(self, page) -> None:
        page.on("dialog", self._dialog)
        self._opened.append(page)

    def _follow_new_tab(self) -> dict[str, Any]:
        """Move into the last tab a step opened; the answer names both tabs."""
        opened = [pg for pg in self._opened if not pg.is_closed() and pg is not self.page]
        self._opened = []
        if not opened:
            return {}
        tab = opened[-1]
        try:
            tab.wait_for_load_state("load", timeout=15_000)
        except Exception:
            pass
        if self.blocked and (tab.url in ("", "about:blank") or not _allowed(tab.url)):
            tab.close()   # its address was refused: stay where the tester was
            return {"newTab": "refused; still in this tab"}
        previous = self.page.url
        self.page = tab
        self._settle()
        return {"newTab": self.page.url, "previousTab": previous}

    def _settle(self) -> None:
        from playwright.sync_api import TimeoutError as PWTimeout
        try:
            self.page.wait_for_load_state("load", timeout=15_000)
            self.page.wait_for_load_state("networkidle", timeout=5_000)
        except PWTimeout:
            pass

    def _where(self) -> dict[str, Any]:
        out = {"url": self.page.url, "title": self.page.title()}
        if self.dialogs:
            out["dialogs"] = self.dialogs
            self.dialogs = []
        if self.blocked:
            out["refused"] = self.blocked
            self.blocked = []
        return out

    def _need_page(self) -> None:
        if self.page is None:
            raise ToolError("Not signed in. Use: as <sign-in>")

    def _one(self, candidates, what: str, nth: int | None):
        """The first kind of match that finds something visible; refuse when it
        finds several and no --nth names one."""
        deadline = time.monotonic() + FIND_TIMEOUT_MS / 1000
        while True:
            for loc in candidates:
                visible = loc.filter(visible=True)
                n = visible.count()
                if n == 1 and nth in (None, 1):
                    return visible.first
                if n > 1:
                    if nth is None:
                        raise ToolError(f"{n} things match {what}. Add --nth 1 to {n} to choose one.")
                    if not 1 <= nth <= n:
                        raise ToolError(f"{n} things match {what}; --nth must be 1 to {n}.")
                    return visible.nth(nth - 1)
                if n == 1:
                    raise ToolError(f"Only 1 thing matches {what}; --nth must be 1.")
            if time.monotonic() >= deadline:
                raise ToolError(f"Nothing visible on the page matches {what}.")
            self.page.wait_for_timeout(250)

    # -- steps
    def sign_in(self, name: str) -> dict[str, Any]:
        name = (name or "").strip()
        if not name:
            raise ToolError("Name the sign-in, such as joe.mentor@bma.test.")
        try:
            secret = creds.password_for(name)
        except creds.CredentialError as exc:
            raise ToolError(str(exc)) from None
        self._hidden.add(secret.reveal())
        if self._context is not None:
            try:
                self.page.request.post(self.base + "/api/portal/logout")
            except Exception:
                pass
            self._context.close()
        self._context = None
        self.page = None
        self.signed_in_as = self.name_shown = ""

        context = self._browser.new_context(viewport=dict(self.viewport))
        context.route("**/*", self._guard)
        page = context.new_page()
        page.on("dialog", self._dialog)
        context.on("page", self._new_tab)   # a tab a page opens later (target=_blank)
        self._context, self.page = context, page
        self._opened = []
        page.goto(self.base + "/", wait_until="load")
        user_box = page.locator("input[name=username]").first
        pass_box = page.locator("input[name=password]").first
        user_box.wait_for(state="visible", timeout=30_000)
        user_box.fill(name)
        pass_box.fill(secret.reveal())
        with page.expect_response(
                lambda r: r.url.endswith("/api/portal/login") and r.request.method == "POST",
                timeout=60_000) as info:
            page.get_by_role("button", name="Sign in", exact=True).first.click()
        resp = info.value
        if resp.status != 200:
            try:
                detail = (resp.json() or {}).get("detail") or ""
            except Exception:
                detail = ""
            pass_box.fill("")
            raise ToolError(f"The sign-in refused {name} (HTTP {resp.status}). {detail}".strip())
        me = page.request.get(self.base + "/api/portal/me")
        shown = ""
        if me.ok:
            try:
                shown = (me.json() or {}).get("name") or ""
            except Exception:
                shown = ""
        self._settle()
        self.signed_in_as, self.name_shown = name, shown
        return {"signedInAs": name, "name": shown, **self._where()}

    def open(self, where: str) -> dict[str, Any]:
        self._need_page()
        url = target_url(self.base, where)
        try:
            resp = self.page.goto(url, wait_until="load")
        except Exception as exc:
            if self.blocked:
                raise ToolError(f"Refused: {url}. The tester reaches only "
                                f"{creds.ASSOCIATION_APPS} and a local copy.") from None
            raise ToolError(f"Could not open {url}: {exc}") from None
        self._settle()
        out = self._where()
        if resp is not None:
            out["status"] = resp.status
        return out

    # What ``--role`` may name, and how each is found.
    ROLES = ("button", "link", "tab", "menuitem", "option", "field", "text")

    def _target(self, text: str, nth: int | None, role: str | None = None):
        """A button, link, tab, field or text, matched the way ``click`` matches.

        Without ``role`` the kinds are tried in order, buttons first. With it
        only that kind is looked for, so a link that has a button's name (a
        partner's name beside a Company button) can still be reached."""
        p = self.page
        if role:
            if role not in self.ROLES:
                raise ToolError(f"--role takes one of: {', '.join(self.ROLES)}.")
            if role == "field":
                kinds = [p.get_by_label(text, exact=True), p.get_by_label(text)]
            elif role == "text":
                kinds = [p.get_by_text(text, exact=True), p.get_by_text(text)]
            else:
                kinds = [p.get_by_role(role, name=text, exact=True), p.get_by_role(role, name=text)]
            return self._one(kinds, f'the {role} "{text}"', nth)
        return self._one([
            p.get_by_role("button", name=text, exact=True),
            p.get_by_role("link", name=text, exact=True),
            p.get_by_role("tab", name=text, exact=True),
            p.get_by_role("menuitem", name=text, exact=True),
            p.get_by_role("option", name=text, exact=True),
            p.get_by_label(text, exact=True),
            p.get_by_text(text, exact=True),
            p.get_by_role("button", name=text),
            p.get_by_role("link", name=text),
            p.get_by_text(text),
        ], f'"{text}"', nth)

    # Two animation frames: a scroll made before them has sent its scroll
    # event by the time they end.
    _TWO_FRAMES_JS = ("() => new Promise(r => requestAnimationFrame("
                      "() => requestAnimationFrame(() => r(true))))")

    # A button that opens a menu says so (aria-haspopup or aria-expanded); the
    # answer is whether it says it is open.
    _MENU_STATE_JS = (
        "e => (e.hasAttribute('aria-haspopup') || e.hasAttribute('aria-expanded'))"
        " ? (e.getAttribute('aria-expanded') || 'false') : null")

    def _ready(self, target) -> None:
        """Bring the target into view and let the page hear about it first.

        The application's menus close on any scroll (``sessions/frontend/app.js``
        ``uiMenuButton``, ``frontend/shared/contact-details.js``). A click on a
        button below the fold scrolled it into view and pressed it at once; the
        scroll event arrived a frame later and shut the menu the click had just
        opened, so the first press "opened nothing" and the second, with the
        button already in view, worked (12-19-26 sitting)."""
        try:
            target.scroll_into_view_if_needed(timeout=FIND_TIMEOUT_MS)
            self.page.evaluate(self._TWO_FRAMES_JS)
            self.page.wait_for_timeout(50)
        except Exception:
            pass   # the click itself will say what is wrong

    def click(self, text: str, nth: int | None, role: str | None = None) -> dict[str, Any]:
        self._need_page()
        target = self._target(text, nth, role)
        self._opened = []
        self._ready(target)
        menu_before = target.evaluate(self._MENU_STATE_JS)
        new_tab = target.evaluate(
            "e => { const a = e.closest('a[target], form[target]');"
            " return !!a && !['', '_self', '_parent', '_top'].includes(a.target); }")
        if new_tab:
            try:
                with self._context.expect_page(timeout=10_000):
                    target.click()
            except Exception:
                pass   # no tab came; the answer simply has no newTab
        else:
            target.click()
        self._settle()
        out: dict[str, Any] = {"clicked": text}
        if role:
            out["role"] = role
        if menu_before is not None and menu_before != "true":
            # It opens a menu: check it did, and press once more if not.
            self.page.evaluate(self._TWO_FRAMES_JS)
            state = self._menu_state(target)
            if state != "true":
                self._ready(target)
                target.click()
                self._settle()
                self.page.evaluate(self._TWO_FRAMES_JS)
                state = self._menu_state(target)
                out["retried"] = ("the menu did not open on the first press; pressed once more, "
                                  + ("and it opened" if state == "true" else "and it is still shut"))
            out["menuOpen"] = state == "true"
        if not self._opened:
            self.page.wait_for_timeout(250)   # a script's window.open gets its turn
        moved = self._follow_new_tab()
        return {**out, **moved, **self._where()}

    def _menu_state(self, target) -> str | None:
        try:
            return target.evaluate(self._MENU_STATE_JS)
        except Exception:
            return None   # the page redrew the button

    # Keys allowed while a password box has the focus: none of them types.
    SAFE_IN_PASSWORD_BOX = frozenset({"tab", "shift+tab", "escape"})

    def press(self, key: str) -> dict[str, Any]:
        self._need_page()
        key = (key or "").strip()
        if not key:
            raise ToolError("Name a key, such as Escape, Enter or Tab.")
        focused = self.page.evaluate(
            "() => { const e = document.activeElement;"
            " if (!e || e === document.body) return null;"
            " return {tag: e.tagName.toLowerCase(), type: (e.type || ''), name: (e.name || ''),"
            " id: (e.id || ''), autocomplete: (e.getAttribute('autocomplete') || '')}; }")
        if focused and is_password_box(focused) and key.lower() not in self.SAFE_IN_PASSWORD_BOX:
            raise ToolError("Refused: a password box has the focus; the tester presses only "
                            "Tab, Shift+Tab or Escape there.")
        self._opened = []
        try:
            self.page.keyboard.press(key)
        except Exception as exc:
            raise ToolError(f'Could not press "{key}": {str(exc).splitlines()[0]}') from None
        self._settle()
        moved = self._follow_new_tab()
        after = self.page.evaluate(
            "() => { const e = document.activeElement;"
            " if (!e || e === document.body) return '';"
            " const label = e.getAttribute('aria-label') || (e.labels && e.labels[0]"
            "   && e.labels[0].innerText) || (['BUTTON','A'].includes(e.tagName) ? e.innerText : '')"
            "   || e.id || '';"
            " return e.tagName.toLowerCase() + (label ? ' \u201c' + label.trim().slice(0, 60)"
            "   + '\u201d' : ''); }")
        return {"pressed": key, "focus": after or "the page", **moved, **self._where()}

    # The nearest element, from the one matched outward, that scrolls.
    _SCROLLER_JS = (
        "e => { let n = e; while (n && n !== document.body && n !== document.documentElement) {"
        " const st = getComputedStyle(n);"
        " if (/(auto|scroll|overlay)/.test(st.overflowY) && n.scrollHeight > n.clientHeight)"
        "   return n; n = n.parentElement; } return null; }")

    def scroll(self, target: str, by: float | None, to: str | None,
               nth: int | None) -> dict[str, Any]:
        self._need_page()
        target = (target or "").strip()
        if to is not None and to not in ("end", "top"):
            raise ToolError("--to takes end or top.")
        if by is not None and to is not None:
            raise ToolError("Give --by or --to, not both.")
        arg = {"by": by, "to": to}
        if target.lower() in ("", "page"):
            res = self.page.evaluate(
                "a => { const s = document.scrollingElement || document.documentElement;"
                " if (a.to === 'end') s.scrollTop = s.scrollHeight;"
                " else if (a.to === 'top') s.scrollTop = 0;"
                " else s.scrollTop += (a.by === null ? window.innerHeight : a.by);"
                " return {scrollHeight: s.scrollHeight, clientHeight: window.innerHeight}; }", arg)
            element = {"scrolled": "the page"}
        else:
            match = self._target(target, nth)
            scroller = match.evaluate_handle(self._SCROLLER_JS)
            if scroller.json_value() is None:
                raise ToolError(f'Nothing that scrolls holds "{target}"; it and every part '
                                f'around it are short enough to show whole. Try: scroll page')
            res = scroller.evaluate(
                "(n, a) => { if (a.to === 'end') n.scrollTop = n.scrollHeight;"
                " else if (a.to === 'top') n.scrollTop = 0;"
                " else n.scrollTop += (a.by === null ? n.clientHeight : a.by);"
                " return {tag: n.tagName.toLowerCase(), id: n.id || '',"
                " scrollTop: Math.round(n.scrollTop), scrollHeight: n.scrollHeight,"
                " clientHeight: n.clientHeight}; }", arg)
            element = {"scrolled": res.pop("tag") + (f"#{res['id']}" if res.get("id") else ""),
                       "scrollTop": res.pop("scrollTop")}
            res.pop("id", None)
        self.page.wait_for_timeout(300)   # a list that loads more on scroll gets its turn
        self._settle()
        out = {**element, "pageScrollY": round(self.page.evaluate("() => window.scrollY")), **res}
        if "scrollTop" in out:   # read again: a list may have grown or moved
            out["atEnd"] = out["scrollTop"] + out["clientHeight"] >= out["scrollHeight"] - 1
        return {**out, **self._where()}

    def attrs(self, text: str, nth: int | None, role: str | None = None) -> dict[str, Any]:
        """How a thing is drawn and whether it can act; never its value."""
        self._need_page()
        target = self._target(text, nth, role)
        info = target.evaluate(
            "e => { const st = getComputedStyle(e);"
            " return {tag: e.tagName.toLowerCase(),"
            " disabled: ('disabled' in e) ? !!e.disabled : null,"
            " ariaDisabled: e.getAttribute('aria-disabled'),"
            " hidden: !!e.hidden, opacity: st.opacity, cursor: st.cursor,"
            " pointerEvents: st.pointerEvents}; }")
        return {"attrs": text, **info, **self._where()}

    MIN_WIDTH, MAX_WIDTH = 320, 3840

    def width(self, pixels: Any) -> dict[str, Any]:
        """The page's width in pixels; the height stays as it is."""
        self._need_page()
        try:
            px = int(pixels)
        except (TypeError, ValueError):
            raise ToolError("Give the width in pixels, such as: width 900") from None
        if not self.MIN_WIDTH <= px <= self.MAX_WIDTH:
            raise ToolError(f"The width must be {self.MIN_WIDTH} to {self.MAX_WIDTH} pixels.")
        self.viewport = {"width": px, "height": self.viewport["height"]}
        self.page.set_viewport_size(dict(self.viewport))
        self.page.wait_for_timeout(300)   # a page's own resize handler gets its turn
        self._settle()
        seen = self.page.evaluate("() => ({innerWidth: window.innerWidth,"
                                  " innerHeight: window.innerHeight})")
        return {"width": px, **seen, **self._where()}

    # The width of the column heading that holds an element, or null.
    _HEADING_WIDTH_JS = (
        "e => { const th = e.closest('th'); if (!th) return null;"
        " return Math.round(th.getBoundingClientRect().width); }")

    def drag(self, text: str, nth: int | None, by: float | None, dy: float | None,
             to: str | None, to_nth: int | None, steps: int | None) -> dict[str, Any]:
        """A real mouse: pressed on one thing, moved in steps, let go elsewhere."""
        self._need_page()
        if (by is None and dy is None) == (to is None):
            raise ToolError("Give --by (and or --dy) pixels, or --to <thing>; one of the two.")
        steps = 10 if steps is None else int(steps)
        if not 1 <= steps <= 200:
            raise ToolError("--steps must be 1 to 200.")
        source = self._target(text, nth)
        source.scroll_into_view_if_needed()
        box = source.bounding_box()
        if not box:
            raise ToolError(f'"{text}" has no place on the page to press.')
        x0, y0 = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        if to is not None:
            dest = self._target(to, to_nth).bounding_box()
            if not dest:
                raise ToolError(f'"{to}" has no place on the page to let go on.')
            x1, y1 = dest["x"] + dest["width"] / 2, dest["y"] + dest["height"] / 2
        else:
            x1, y1 = x0 + (by or 0), y0 + (dy or 0)
        before = source.evaluate(self._HEADING_WIDTH_JS)
        mouse = self.page.mouse
        mouse.move(x0, y0)
        mouse.down()
        mouse.move(x1, y1, steps=steps)
        mouse.up()
        self.page.wait_for_timeout(300)   # a save on let-go gets its turn
        self._settle()
        out: dict[str, Any] = {"dragged": text, "from": [round(x0), round(y0)],
                               "to": [round(x1), round(y1)]}
        if before is not None:
            try:
                after = source.evaluate(self._HEADING_WIDTH_JS)
            except Exception:
                after = None   # the page redrew the heading
            out.update({"headingWidthBefore": before, "headingWidthAfter": after})
        return {**out, **self._where()}

    def _field(self, label: str, nth: int | None):
        p = self.page
        return self._one([
            p.get_by_label(label, exact=True),
            p.get_by_placeholder(label, exact=True),
            p.get_by_label(label),
            p.get_by_placeholder(label),
        ], f'the field "{label}"', nth)

    def fill(self, label: str, value: str, nth: int | None) -> dict[str, Any]:
        self._need_page()
        if is_password_box({}, label):
            raise ToolError("Refused: the tester never types into a password box.")
        if value in self._hidden:
            raise ToolError("Refused: that value is a stored password.")
        field = self._field(label, nth)
        info = field.evaluate(
            "e => ({tag: e.tagName.toLowerCase(), type: (e.type || ''), name: (e.name || ''),"
            " id: (e.id || ''), autocomplete: (e.getAttribute('autocomplete') || '')})")
        if is_password_box(info):
            raise ToolError("Refused: the tester never types into a password box.")
        field.fill(value)
        return {"filled": label, **self._where()}

    def choose(self, label: str, option: str, nth: int | None) -> dict[str, Any]:
        self._need_page()
        field = self._field(label, nth)
        try:
            chosen = field.select_option(label=option, timeout=FIND_TIMEOUT_MS)
        except Exception:
            try:
                chosen = field.select_option(value=option, timeout=FIND_TIMEOUT_MS)
            except Exception:
                raise ToolError(f'"{label}" has no choice "{option}".') from None
        self._settle()
        return {"chose": option, "values": chosen, **self._where()}

    def wait(self, text: str, seconds: float) -> dict[str, Any]:
        self._need_page()
        from playwright.sync_api import TimeoutError as PWTimeout
        try:
            self.page.get_by_text(text).filter(visible=True).first.wait_for(
                state="visible", timeout=seconds * 1000)
        except PWTimeout:
            raise ToolError(f'"{text}" did not appear within {seconds:g} seconds.') from None
        return {"appeared": text, **self._where()}

    def text(self) -> dict[str, Any]:
        self._need_page()
        return {"text": self.page.inner_text("body"), **self._where()}

    def shot(self, name: str, full: bool) -> dict[str, Any]:
        self._need_page()
        folder = _private_dir(shots_dir())
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name or "").strip("-")[:60] or "page"
        path = folder / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{slug}.png"
        self.page.screenshot(path=str(path), full_page=full)
        return {"shot": str(path), **self._where()}

    def status(self) -> dict[str, Any]:
        out: dict[str, Any] = {"base": self.base, "signedInAs": self.signed_in_as,
                               "name": self.name_shown}
        if self.page is not None:
            out.update(self._where())
        return out

    def close(self) -> None:
        try:
            if self.page is not None:
                try:
                    self.page.request.post(self.base + "/api/portal/logout")
                except Exception:
                    pass
            if self._context is not None:
                self._context.close()
            self._browser.close()
        finally:
            self._hidden.clear()
            self._pw.stop()

    def handle(self, req: dict[str, Any]) -> dict[str, Any]:
        cmd = req.get("cmd")
        nth = req.get("nth")
        if cmd == "as":
            return self.sign_in(req.get("signin", ""))
        if cmd == "open":
            return self.open(req.get("where", ""))
        if cmd == "click":
            return self.click(req.get("text", ""), nth, req.get("role"))
        if cmd == "press":
            return self.press(req.get("key", ""))
        if cmd == "scroll":
            return self.scroll(req.get("target", ""), req.get("by"), req.get("to"), nth)
        if cmd == "attrs":
            return self.attrs(req.get("text", ""), nth, req.get("role"))
        if cmd == "width":
            return self.width(req.get("pixels"))
        if cmd == "drag":
            return self.drag(req.get("text", ""), nth, req.get("by"), req.get("dy"),
                             req.get("to"), req.get("to_nth"), req.get("steps"))
        if cmd == "fill":
            return self.fill(req.get("label", ""), req.get("value", ""), nth)
        if cmd == "choose":
            return self.choose(req.get("label", ""), req.get("option", ""), nth)
        if cmd == "wait":
            return self.wait(req.get("text", ""), float(req.get("seconds") or 30))
        if cmd == "text":
            return self.text()
        if cmd == "shot":
            return self.shot(req.get("name", ""), bool(req.get("full")))
        if cmd == "status":
            return self.status()
        raise ToolError(f"Unknown step: {cmd}")


def _serve(base: str, headed: bool, idle_minutes: float) -> int:
    run = session_dir()
    sock_path = _sock_path()
    _pid_path().write_text(str(os.getpid()))
    server = Server(base, headed, idle_minutes)
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    old_umask = os.umask(0o077)
    try:
        listener.bind(str(sock_path))
    finally:
        os.umask(old_umask)
    listener.listen(1)
    listener.settimeout(30)
    print("ready", flush=True)
    last = time.monotonic()
    try:
        while True:
            try:
                conn, _ = listener.accept()
            except socket.timeout:
                if time.monotonic() - last > server.idle:
                    print("idle: stopping", flush=True)
                    break
                continue
            last = time.monotonic()
            with conn:
                conn.settimeout(STEP_TIMEOUT)
                req = _read_line(conn)
                cmd = req.get("cmd")
                print(f"step: {cmd}", flush=True)   # the step's name only, never its values
                if cmd == "stop":
                    _send(conn, {"ok": True, "stopped": True})
                    break
                try:
                    reply = {"ok": True, **server.handle(req)}
                except ToolError as exc:
                    reply = {"ok": False, "error": str(exc)}
                except Exception as exc:  # a Playwright failure: say what, never a value typed
                    reply = {"ok": False, "error": f"{type(exc).__name__}: {exc}".splitlines()[0]}
                _send(conn, server.redact(reply))
    finally:
        try:
            server.close()
        finally:
            listener.close()
            shutil.rmtree(run, ignore_errors=True)
    return 0


# --- the client -----------------------------------------------------------------

def _send(conn: socket.socket, obj: dict[str, Any]) -> None:
    conn.sendall((json.dumps(obj) + "\n").encode("utf-8"))


def _read_line(conn: socket.socket) -> dict[str, Any]:
    buf = b""
    while not buf.endswith(b"\n"):
        chunk = conn.recv(65536)
        if not chunk:
            break
        buf += chunk
    return json.loads(buf.decode("utf-8") or "{}")


def _ask(req: dict[str, Any], timeout: float = STEP_TIMEOUT) -> dict[str, Any]:
    if not _sock_path().exists():
        raise ToolError("No tester browser is running. Start one with: start --as <sign-in>")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(timeout)
        try:
            conn.connect(str(_sock_path()))
        except OSError:
            raise ToolError("The tester browser does not answer. Use: stop") from None
        _send(conn, req)
        return _read_line(conn)


def _server_pid() -> int | None:
    """The background browser's process id, only when that process is ours."""
    try:
        pid = int(_pid_path().read_text().strip())
    except (OSError, ValueError):
        return None
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    except OSError:
        return None
    if any(a.endswith(b"browser.py") for a in cmdline) and b"_serve" in cmdline:
        return pid
    return None


def _start(signin: str, base_url: str, headed: bool, idle_minutes: float) -> dict[str, Any]:
    try:
        base = creds.check_address(base_url)
    except creds.AddressError as exc:
        raise ToolError(str(exc)) from None
    try:
        known = creds.signins()
    except creds.CredentialError as exc:
        raise ToolError(str(exc)) from None
    if signin not in known:
        raise ToolError(f"The credential file holds no password for {signin}. Doug adds it with: "
                        f"{creds.SET_COMMAND} --only {signin}")
    if _server_pid() is not None:
        raise ToolError("A tester browser is already running. Use: as <sign-in>, or stop it first.")
    run = session_dir()
    shutil.rmtree(run, ignore_errors=True)   # what a crashed run left behind
    _private_dir(run)
    _private_dir(run / "tmp")
    if len(str(_sock_path())) > 100:
        raise ToolError(f"The folder {run} is too deep for a local socket; set {ENV_HOME} shorter.")
    env = {k: v for k, v in os.environ.items() if k not in ("DEBUG", "PWDEBUG", "DEBUG_FILE")}
    env["TMPDIR"] = str(run / "tmp")   # the browser's temporary profile lives here, deleted by stop
    cmd = [sys.executable, str(Path(__file__).resolve()), "_serve", "--base-url", base,
           "--idle-minutes", str(idle_minutes)] + (["--headed"] if headed else [])
    with open(run / "browser.log", "ab") as log:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                env=env, start_new_session=True, cwd=str(REPO))
    deadline = time.monotonic() + START_TIMEOUT
    while not _sock_path().exists():
        if proc.poll() is not None or time.monotonic() > deadline:
            _stop()
            raise ToolError("The tester browser did not start (is Playwright's Chromium installed? "
                            "uv run playwright install chromium).")
        time.sleep(0.2)
    reply = _ask({"cmd": "as", "signin": signin}, timeout=START_TIMEOUT)
    if not reply.get("ok"):
        _stop()
    return reply


def _stop() -> dict[str, Any]:
    stopped = False
    if _sock_path().exists():
        try:
            stopped = bool(_ask({"cmd": "stop"}, timeout=30).get("stopped"))
        except (ToolError, OSError, ValueError):
            stopped = False
    pid = _server_pid()
    if pid is not None:
        deadline = time.monotonic() + 15
        while _server_pid() is not None and time.monotonic() < deadline:
            time.sleep(0.2)
        if _server_pid() is not None:
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            time.sleep(1)
            if _server_pid() is not None:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    shutil.rmtree(session_dir(), ignore_errors=True)
    left = session_dir().exists()
    return {"ok": not left, "stopped": stopped or pid is not None,
            "signedInStateLeft": left, "folder": str(session_dir())}


def _print(reply: dict[str, Any]) -> None:
    if not reply.get("ok"):
        print(f"Error: {reply.get('error')}")
        return
    if "text" in reply:
        print(reply["text"])
        print(f"--- {reply.get('url', '')}")
    else:
        for key, value in reply.items():
            if key == "ok":
                continue
            print(f"{key}: {value}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The tester's own browser (#144).")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("start", help="start the background browser signed in as a sign-in")
    p.add_argument("--as", dest="signin", required=True)
    p.add_argument("--base-url", default=creds.ASSOCIATION_APPS)
    p.add_argument("--headed", action="store_true")
    p.add_argument("--idle-minutes", type=float, default=60.0)
    p = sub.add_parser("_serve")
    p.add_argument("--base-url", required=True)
    p.add_argument("--headed", action="store_true")
    p.add_argument("--idle-minutes", type=float, default=60.0)
    p = sub.add_parser("as", help="sign out, then sign in as another sign-in")
    p.add_argument("signin")
    p = sub.add_parser("open", help="open a page: a path such as /mentorsessions")
    p.add_argument("where")
    p = sub.add_parser("click", help="click a button, link, tab or text")
    p.add_argument("text")
    p.add_argument("--nth", type=int)
    p.add_argument("--role", choices=Server.ROLES,
                   help="look only for this kind of thing (default: buttons first, then links, …)")
    p = sub.add_parser("press", help="press a key (Escape, Enter, Tab…) on what has the focus")
    p.add_argument("key")
    p = sub.add_parser("scroll", help="scroll a part of the page, or the page, and report where")
    p.add_argument("target", nargs="?", default="page")
    how = p.add_mutually_exclusive_group()
    how.add_argument("--by", type=float, help="pixels; negative scrolls up")
    how.add_argument("--to", choices=("end", "top"))
    p.add_argument("--nth", type=int)
    p = sub.add_parser("attrs", help="tag, disabled, aria-disabled, hidden, opacity, cursor")
    p.add_argument("text")
    p.add_argument("--nth", type=int)
    p.add_argument("--role", choices=Server.ROLES)
    p = sub.add_parser("width", help="set the page's width in pixels (the height stays)")
    p.add_argument("pixels", type=int)
    p = sub.add_parser("drag", help="drag with the mouse from a thing, by pixels or onto a thing")
    p.add_argument("text")
    p.add_argument("--nth", type=int)
    where = p.add_mutually_exclusive_group(required=True)
    where.add_argument("--by", type=float, help="pixels to the right; negative goes left")
    where.add_argument("--to", help="a thing to let go on, named as click names it")
    p.add_argument("--dy", type=float, help="pixels down; negative goes up (with --by)")
    p.add_argument("--to-nth", dest="to_nth", type=int)
    p.add_argument("--steps", type=int, help="small moves between press and let go (10)")
    p = sub.add_parser("fill", help="type into a field named by its label (never a password box)")
    p.add_argument("label")
    p.add_argument("value")
    p.add_argument("--nth", type=int)
    p = sub.add_parser("choose", help="pick an option in a drop-down named by its label")
    p.add_argument("label")
    p.add_argument("option")
    p.add_argument("--nth", type=int)
    p = sub.add_parser("wait", help="wait for text to appear")
    p.add_argument("text")
    p.add_argument("--seconds", type=float, default=30.0)
    sub.add_parser("text", help="the page's visible text")
    p = sub.add_parser("shot", help="a screenshot, saved under ~/.cache/cbm-tester/shots/")
    p.add_argument("name", nargs="?", default="page")
    p.add_argument("--full", action="store_true")
    sub.add_parser("status", help="who is signed in, and where")
    sub.add_parser("stop", help="sign out, close the browser and delete the signed-in state")
    args = parser.parse_args(argv)

    if args.cmd == "_serve":
        try:
            base = creds.check_address(args.base_url)
        except creds.AddressError as exc:
            print(exc)
            return 2
        return _serve(base, args.headed, args.idle_minutes)
    try:
        if args.cmd == "start":
            reply = _start(args.signin.strip(), args.base_url, args.headed, args.idle_minutes)
        elif args.cmd == "stop":
            reply = _stop()
        else:
            req = {k: v for k, v in vars(args).items() if v is not None}
            reply = _ask(req)
    except ToolError as exc:
        reply = {"ok": False, "error": str(exc)}
    _print(reply)
    return 0 if reply.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
