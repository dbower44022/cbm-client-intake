"""A small, safe Markdown renderer for documents shown inside the application
(prds/132-release-notes-plan.md, build choice 2): the release notes first.

It draws headings, paragraphs, bulleted and numbered lists (one level of
nesting by indentation), tables, **bold**, *italic* and `code`. Everything
else is escaped: a link, an image or raw HTML in the text shows as the text
it is, never as markup. The courses' reader (``courses/render.py``) has no
tables, which the technical notes need.

``render(md, drop_title=True, drop_change_log=True)``:

- ``drop_title`` leaves out a first ``#`` heading, which the pop-up already
  shows as its title.
- ``drop_change_log`` leaves out a ``Change log`` section and everything
  under it, down to the next heading of the same or a higher level.
- ``shift`` lowers every heading by that many levels (``#`` becomes ``h3``
  with the default 2), so a note sits under its pop-up's own heading.
"""

from __future__ import annotations

import re
from html import escape

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_LIST = re.compile(r"^(\s*)([-*+]|\d{1,3}[.)])\s+(.*)$")
_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")
# Inline marks, matched on the raw text so escaping never splits a mark:
# code first (its content is literal), then bold, then italic.
_INLINE = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|__(.+?)__|(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])"
                     r"|(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])")


def inline(text: str) -> str:
    """One line of text with its marks drawn and everything else escaped."""
    out: list[str] = []
    pos = 0
    for m in _INLINE.finditer(text):
        out.append(escape(text[pos:m.start()]))
        code, bold, bold2, ital, ital2 = m.groups()
        if code is not None:
            out.append(f"<code>{escape(code)}</code>")
        elif bold is not None or bold2 is not None:
            out.append(f"<strong>{inline(bold if bold is not None else bold2)}</strong>")
        else:
            out.append(f"<em>{inline(ital if ital is not None else ital2)}</em>")
        pos = m.end()
    out.append(escape(text[pos:]))
    return "".join(out)


def _cells(line: str) -> list[str]:
    row = line.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", row)]


def _is_table_start(lines: list[str], i: int) -> bool:
    return ("|" in lines[i] and i + 1 < len(lines) and bool(_TABLE_RULE.match(lines[i + 1]))
            and "|" in lines[i + 1])


def strip_change_log(md: str) -> str:
    """The text without its ``Change log`` section."""
    lines = md.split("\n")
    out: list[str] = []
    skip_level = 0
    fenced = False
    for line in lines:
        if _FENCE.match(line):
            fenced = not fenced
        h = None if fenced else _HEADING.match(line)
        if skip_level:
            if h and len(h.group(1)) <= skip_level:
                skip_level = 0
            else:
                continue
        if h and h.group(2).strip().lower().rstrip(":") == "change log":
            skip_level = len(h.group(1))
            continue
        out.append(line)
    return "\n".join(out).rstrip() + "\n"


def render(md: str, *, drop_title: bool = True, drop_change_log: bool = True, shift: int = 2) -> str:
    """The Markdown ``md`` as safe HTML."""
    text = str(md or "").replace("\r\n", "\n").replace("\r", "\n")
    if drop_change_log:
        text = strip_change_log(text)
    lines = text.split("\n")
    if drop_title:
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            if re.match(r"^#\s+", line):
                lines = lines[i + 1:]
            break
    html: list[str] = []
    para: list[str] = []
    i = 0

    def flush() -> None:
        if para:
            html.append("<p>" + inline(" ".join(p.strip() for p in para)) + "</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            flush()
            i += 1
            continue
        if _FENCE.match(line):
            flush()
            body: list[str] = []
            i += 1
            while i < len(lines) and not _FENCE.match(lines[i]):
                body.append(lines[i])
                i += 1
            html.append("<pre><code>" + escape("\n".join(body)) + "</code></pre>")
            i += 1
            continue
        h = _HEADING.match(line)
        if h:
            flush()
            level = min(6, len(h.group(1)) + shift)
            html.append(f"<h{level}>{inline(h.group(2))}</h{level}>")
            i += 1
            continue
        if _is_table_start(lines, i):
            flush()
            head = _cells(lines[i])
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip() and "|" in lines[i]:
                rows.append(_cells(lines[i]))
                i += 1
            parts = ["<table><thead><tr>", "".join(f"<th>{inline(c)}</th>" for c in head),
                     "</tr></thead><tbody>"]
            for r in rows:
                r = (r + [""] * len(head))[:len(head)]
                parts.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            parts.append("</tbody></table>")
            html.append("".join(parts))
            continue
        if _LIST.match(line):
            flush()
            i = _list(lines, i, html)
            continue
        if re.match(r"^\s*([-*_])(\s*\1){2,}\s*$", line):
            flush()
            html.append("<hr />")
            i += 1
            continue
        para.append(line)
        i += 1
    flush()
    return "\n".join(html)


def _list(lines: list[str], i: int, html: list[str]) -> int:
    """A list starting at ``lines[i]``, with one level of nested items (an
    item indented further than the first); a line indented under an item,
    not itself an item, continues that item's text."""
    first = _LIST.match(lines[i])
    assert first is not None
    base = len(first.group(1).expandtabs(4))
    tag = "ol" if first.group(2)[0].isdigit() else "ul"
    items: list[tuple[str, list[str], str]] = []  # (text, nested items, nested tag)
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            # A blank line ends the list unless the next line is an item of it.
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if _LIST.match(nxt):
                i += 1
                continue
            break
        m = _LIST.match(line)
        if m:
            indent = len(m.group(1).expandtabs(4))
            if indent > base and items:
                text, nested, ntag = items[-1]
                ntag = ntag or ("ol" if m.group(2)[0].isdigit() else "ul")
                nested.append(m.group(3))
                items[-1] = (text, nested, ntag)
            elif indent >= base or not items:
                if items and ("ol" if m.group(2)[0].isdigit() else "ul") != tag:
                    break
                items.append((m.group(3), [], ""))
            else:
                break
            i += 1
            continue
        if line.startswith((" ", "\t")) and items and not _HEADING.match(line.strip()):
            text, nested, ntag = items[-1]
            if nested:
                nested[-1] += " " + line.strip()
            else:
                text += " " + line.strip()
            items[-1] = (text, nested, ntag)
            i += 1
            continue
        break
    out = [f"<{tag}>"]
    for text, nested, ntag in items:
        sub = ""
        if nested:
            sub = f"<{ntag}>" + "".join(f"<li>{inline(n)}</li>" for n in nested) + f"</{ntag}>"
        out.append(f"<li>{inline(text)}{sub}</li>")
    out.append(f"</{tag}>")
    html.append("".join(out))
    return i


#: Every tag ``render`` draws: the page builds these and no other.
TAGS = frozenset({"h3", "h4", "h5", "h6", "p", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td",
                  "strong", "em", "code", "pre", "hr"})


def nodes(md: str, **kw) -> list:
    """The note as a tree a page builds with ``createElement`` and
    ``textContent``, never by parsing HTML (UI-30's Help, the header's
    guard): a text is a string, an element ``[tag, [children]]`` with ``tag``
    one of :data:`TAGS`. Built from :func:`render`'s output, which holds only
    those tags and escaped text."""
    from html.parser import HTMLParser

    root: list = []
    stack: list[list] = [root]

    class _Tree(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag not in TAGS:
                return
            node = [tag, []]
            stack[-1].append(node)
            if tag != "hr":
                stack.append(node[1])

        def handle_startendtag(self, tag, attrs):
            if tag in TAGS:
                stack[-1].append([tag, []])

        def handle_endtag(self, tag):
            if tag in TAGS and tag != "hr" and len(stack) > 1:
                stack.pop()

        def handle_data(self, data):
            if data.strip() or (stack[-1] is not root and data):
                stack[-1].append(data)

    parser = _Tree(convert_charrefs=True)
    parser.feed(render(md, **kw))
    parser.close()
    return root
