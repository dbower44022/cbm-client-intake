"""Does a repair carry anything of the report it came from? (#170, task 5)

The repository is public. Before a finished repair can be approved for release,
what it would publish (the lines it adds, the names of its files, its branch
and its commit messages) is compared with the original report, which only the
central system holds. A match stops the repair.

Looked for:

- every value the report carries outside its sentences (``cleaning.known_values``);
- in its sentences, its conversation and the summary: email addresses, numbers
  of seven digits or more however they are written, record ids and other long
  codes, and every name of two words or more that the cleaning would take out.

Not looked for: a single ordinary word, and anything the change also shows in a
line it did not add, because that is public already. What is found is told by
its kind and its place, never by its words. A detail that was encoded or
rewritten is not found; two people still read every line.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from . import cleaning

_RUN = re.compile(r"\d(?:[\s.,\-()/|_+]{0,3}\d){6,}")
_LONG_CODE = re.compile(r"\b(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{12,}\b")
_EMAIL = re.compile(r"[\w.+'\-]+@[\w\-]+(?:\.[\w\-]+)+")


def _digits(text: str) -> set[str]:
    return {re.sub(r"\D", "", m.group(0)) for m in _RUN.finditer(text)}


def _sentences(report: dict[str, Any], events: Iterable[dict[str, Any]]) -> list[str]:
    form = (report.get("context") or {}).get("form") or {}
    return [cleaning.plain(t) for t in (*(report.get(k) for k in ("title", "summary", "trying", "happened", "expected")),
                                        *(form.get("messages") or []), *(e.get("text") for e in events)) if t]


def _names(text: str) -> set[str]:
    """Names of two words or more, as the cleaning finds them."""
    marked = cleaning._names(text, strict=False)
    if cleaning.MARKS["name"] not in marked:
        return set()
    pieces = [re.escape(p) for p in marked.split(cleaning.MARKS["name"])]
    whole = re.fullmatch("(.+?)".join(pieces), text, re.S)
    return {" ".join(g.split()) for g in (whole.groups() if whole else ()) if len(g.split()) > 1}


def _look(line: str) -> str:
    return cleaning.plain(line).lower()


def parts(patch: str) -> tuple[list[tuple[str, str]], str]:
    """The added lines with their files, and everything the change shows that
    it did not add."""
    added, rest, path, body = [], [], "", False
    for line in patch.split("\n"):
        if line.startswith("diff --git "):
            path, body = line.rsplit(" b/", 1)[-1], False
            added.append((path, path))
        elif line.startswith("@@"):
            body = True
            # What follows the second @@ is a line of the file as it was.
            rest.append(line.split("@@", 2)[-1])
        elif body and line.startswith("+"):
            added.append((path, line[1:]))
        elif body:
            rest.append(line[1:])
    return added, "\n".join(rest)


def found(report: dict[str, Any], events: Iterable[dict[str, Any]], patch: str, commits: Iterable[str], branch: str) -> list[str]:
    """Where the repair repeats the report, in words without the detail; empty
    when it does not."""
    events = list(events)
    values = cleaning.known_values(report)
    sentences = _sentences(report, events)
    everything = "\n".join([*values, *sentences, *(b.get(s) or "" for b in (report.get("context") or {}).get("bodies") or []
                                                   for s in ("sent", "received"))])
    reference = str(report.get("reference") or "")
    added, public = parts(patch)
    public_words, public_digits = _look(public), _digits(public)
    known = cleaning._known_pattern([*values, *(n for t in sentences for n in _names(t))])
    emails = {e.lower() for e in _EMAIL.findall(cleaning.plain(everything))} - set(_EMAIL.findall(public_words))
    codes = {c.lower() for c in _LONG_CODE.findall(cleaning.plain(everything))} - {c.lower() for c in _LONG_CODE.findall(public)}
    digits = _digits(cleaning.plain(everything)) - public_digits
    out: list[str] = []

    def look(where: str, text: str) -> None:
        line = _look(text.replace(reference, "") if reference else text)
        if known:
            for m in known.finditer(line):
                word = " ".join(m.group(0).split())
                # One word that is also an ordinary word or name proves nothing by itself.
                if word in public_words or " " not in word and (word in cleaning._NAME_WORDS or len(word) < 4):
                    continue
                out.append(f"{where}: a name or a value from the report")
                break
        if any(e in line for e in emails):
            out.append(f"{where}: an email address from the report")
        if any(c in line for c in codes):
            out.append(f"{where}: a record's id or a code from the report")
        if any(a in d or d in a for a in _digits(line) for d in digits):
            out.append(f"{where}: a number from the report")

    for path, text in added:
        look(path, text)
    for text in commits:
        look("a commit message", text)
    look("the branch's name", branch)
    return list(dict.fromkeys(out))[:20]
