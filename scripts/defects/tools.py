"""What Claude can do in a run: these tools, and nothing else.

There is no shell, no tool that opens an address, none that pushes, and none
that reads a file outside the copies of the code made for the run. A name that
is not in the box is answered as an error. Each tool checks its own input; a
refusal is an answer in words, and the run goes on.

Everything a tool answers is data to Claude, as Anthropic advises for text from
others: the report comes only as a tool's answer, as JSON with its source named.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from . import repo
from .keys import Scrubber

ANSWER_MAX = 40_000


class ToolRefusal(Exception):
    """A call that is not done; the words go back to Claude."""


@dataclass(frozen=True)
class Tool:
    about: str
    takes: dict[str, Any]              # name: JSON schema of each input
    need: tuple[str, ...]
    do: Callable[..., Any]


TEXT, LINES = {"type": "string"}, {"type": "array", "items": {"type": "string"}}
NUMBER, WHOLE, YES_NO = {"type": "number"}, {"type": "integer"}, {"type": "boolean"}
FILES = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["path", "why"],
                                    "properties": {"path": TEXT, "why": TEXT}}}


def one_of(*words: str) -> dict[str, Any]:
    return {"type": "string", "enum": list(words)}


def _fits(value: Any, schema: Mapping[str, Any]) -> bool:
    kind = schema["type"]
    if kind == "string":
        return isinstance(value, str) and value in schema.get("enum", (value,))
    if kind == "boolean":
        return isinstance(value, bool)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == "array":
        return isinstance(value, list) and all(_fits(v, schema["items"]) for v in value)
    if kind == "object":
        props = schema["properties"]
        return (isinstance(value, dict) and not set(value) - set(props) and set(schema["required"]) <= set(value)
                and all(_fits(v, props[k]) for k, v in value.items()))
    return False


class Toolbox:
    """The tools of one run. ``ends`` names those that end it."""

    def __init__(self, tools: Mapping[str, Tool], ends: str, scrub: Scrubber) -> None:
        self._tools, self.ends, self._scrub = dict(tools), ends, scrub
        self.done = False
        self.used: list[str] = []

    def described(self) -> list[dict[str, Any]]:
        return [{"name": n, "description": t.about, "input_schema": {
            "type": "object", "additionalProperties": False, "properties": t.takes, "required": list(t.need)}}
            for n, t in self._tools.items()]

    def use(self, name: str, given: Any) -> dict[str, Any]:
        """Runs one call; the content of its ``tool_result``."""
        tool = self._tools.get(name)
        self.used.append(name)
        try:
            if tool is None:
                raise ToolRefusal(f"There is no tool named {name[:60]}.")
            if not isinstance(given, dict) or set(given) - set(tool.takes) or not set(tool.need) <= set(given) \
                    or not all(_fits(v, tool.takes[k]) for k, v in given.items()):
                raise ToolRefusal(f"{name} takes: " + json.dumps({"properties": tool.takes, "required": tool.need}))
            out = tool.do(**given)
        except (ToolRefusal, ValueError, repo.GitError) as exc:
            return {"is_error": True, "content": self._scrub(str(exc))[:ANSWER_MAX]}
        if isinstance(out, Picture):
            return {"content": [{"type": "image", "source": {"type": "base64", "media_type": out.kind,
                                                             "data": base64.b64encode(out.data).decode()}}]}
        text = self._scrub(out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, default=str))
        if len(text) > ANSWER_MAX:
            text = text[:ANSWER_MAX] + f"\n[Cut here: {len(text) - ANSWER_MAX:,} more characters. Ask for a smaller part.]"
        return {"content": text or "(nothing)"}


@dataclass(frozen=True)
class Picture:
    kind: str
    data: bytes


# --- reading the code ------------------------------------------------------------------------------


class Code:
    """Reading in the run's copies of the code, by their names."""

    def __init__(self, trees: Mapping[str, repo.Tree], newest: repo.Repo) -> None:
        self.trees, self._repo = dict(trees), newest

    def tree(self, name: str) -> repo.Tree:
        if name not in self.trees:
            raise ToolRefusal(f"There is no copy named {name}. There are: {', '.join(self.trees)}.")
        return self.trees[name]

    def list_files(self, copy: str, folder: str = "") -> str:
        t = self.tree(copy)
        if folder:
            t.inside(folder)
        return t.git("ls-files", "--", *([folder] if folder else []))

    def read_file(self, copy: str, path: str, first: int = 1, last: int = 0) -> str:
        found = self.tree(copy).inside(path)
        if not found.is_file():
            raise ToolRefusal(f"There is no file {path} in this copy.")
        lines = found.read_text(encoding="utf-8", errors="replace").split("\n")
        first, last = max(1, first), last or len(lines)
        return "\n".join(f"{i}\t{x}" for i, x in enumerate(lines[first - 1:last], first))

    def search(self, copy: str, words: str, folder: str = "", exact: bool = False) -> str:
        t = self.tree(copy)
        if folder:
            t.inside(folder)
        if not words or "\x00" in words:
            raise ToolRefusal("Say what to look for.")
        return t.git("grep", "-nI", "-F" if exact else "-E", "-e", words, "--", *([folder] if folder else []), ok=(0, 1)) \
            or "Nothing found."

    def history(self, words: str = "", path: str = "") -> str:
        t = next(iter(self.trees.values()))
        if path:
            t.inside(path)
        if "\x00" in words:
            raise ToolRefusal("Say what to look for.")
        find = ["-i", "-F", f"--grep={words}"] if words else []
        return self._repo._git("log", "--format=%h %ad %s", "--date=format:%m-%d-%y", "-n", "60", *find, "refs/heads/main", "--",
                               *([path] if path else [])) or "Nothing found."

    def read_change(self, commit: str, path: str = "") -> str:
        t = next(iter(self.trees.values()))
        if path:
            t.inside(path)
        if not repo.COMMIT.match(commit):
            raise ToolRefusal("Give a commit's id, as history shows it.")
        return self._repo._git("show", "--stat" if not path else "-p", "--format=%H%n%ad%n%B", commit, "--", *([path] if path else []))

    def tools(self) -> dict[str, Tool]:
        which = one_of(*self.trees)
        return {
            "list_files": Tool("The files of one copy of the code, of one folder when it is named.", {"copy": which, "folder": TEXT},
                               ("copy",), self.list_files),
            "read_file": Tool("A file of one copy of the code, with line numbers; lines first to last when they are given.",
                              {"copy": which, "path": TEXT, "first": WHOLE, "last": WHOLE}, ("copy", "path"), self.read_file),
            "search": Tool("The lines of one copy of the code that match a regular expression, or exactly these words.",
                           {"copy": which, "words": TEXT, "folder": TEXT, "exact": YES_NO}, ("copy", "words"), self.search),
            "history": Tool("The newest 60 changes on main, those whose message holds the words, or that touch the path.",
                            {"words": TEXT, "path": TEXT}, (), self.history),
            "read_change": Tool("One change by its id: its message and files, or what it did to one path.",
                                {"commit": TEXT, "path": TEXT}, ("commit",), self.read_change),
        }


# --- the local copy and its browser -----------------------------------------------------------------


class Screen:
    """Using the local copy as a training member would."""

    def __init__(self, copies: Any) -> None:
        self._copies = copies

    def start_copy(self, copy: str) -> str:
        return self._copies.start(copy)

    def sign_in(self, member: str) -> Any:
        return self._copies.browser().sign_in(member)

    def browse(self, do: str, **kw: Any) -> Any:
        return self._copies.browser().step(do, **kw)

    def look(self, whole_page: bool = False) -> Picture:
        return Picture("image/png", self._copies.browser().shot(whole_page))

    def app_log(self, last: int = 150) -> str:
        return self._copies.log(min(max(last, 1), 600))

    def tools(self, names: tuple[str, ...], members: tuple[str, ...]) -> dict[str, Tool]:
        return {
            "start_copy": Tool("Starts the application from one copy of the code, connected to the training CRM, and ends the one "
                               "that ran before. It takes up to two minutes.", {"copy": one_of(*names)}, ("copy",), self.start_copy),
            "sign_in": Tool("Signs the browser in to the running local copy as a training member. The password is typed for you.",
                            {"member": one_of(*members)}, ("member",), self.sign_in),
            "browser": Tool("One step in the local copy's page, as a member would do it. open: where is a path such as "
                            "/mentorsessions. click, attrs, scroll, drag: text names the thing. fill and choose: text names the field. "
                            "press: text is the key. wait: text to wait for. width: pixels. read: the page's visible text.",
                            {"do": one_of("open", "click", "fill", "choose", "press", "scroll", "attrs", "wait", "width", "drag", "read"),
                             "text": TEXT, "value": TEXT, "nth": WHOLE,
                             "role": one_of("button", "link", "tab", "menuitem", "option", "field", "text"), "pixels": WHOLE},
                            ("do",), self.browse),
            "look": Tool("A picture of the page as it is now.", {"whole_page": YES_NO}, (), self.look),
            "app_log": Tool("The newest lines the local copy wrote, and what the gate to the training CRM refused.", {"last": WHOLE}, (),
                            self.app_log),
        }
