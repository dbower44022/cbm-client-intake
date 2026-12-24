"""Whether an uploaded file is what it says and carries nothing it may not
(#158, ruling RD4, task 4).

**The rules.** The contents match the type the file was sent as. Refused:
macros, controls and add-ins; any file inside the file, except the workbook
behind a chart, which is held to the same rules; anything loaded from outside,
a template above all; a file that unpacks beyond the limit. A person still
approves every file: this is no search for viruses.

**A file is hostile until it has passed.** So :func:`check` reads it in a
process of its own (this module, run as a script), which has no settings, keys
or environment, a limit on memory and time, and the lowest priority. Whatever
goes wrong in there, an endless file or a crash, ends as a refusal in words,
and the worker goes on delivering. A video is never copied: :class:`Video`
reads its structure as the bytes go past.

As a script this module imports nothing but Python's own library. No file is
ever unpacked to a name found inside an archive.
"""

from __future__ import annotations

import codecs
import json
import mmap
import os
import posixpath
import re
import struct
import sys
import tempfile
import zipfile
import zlib
from typing import Any, BinaryIO, Callable, Optional
from xml.parsers import expat

#: The checking process: its memory beyond the file's own size, its processor
#: time, and how long it is waited for.
MEMORY = 320 * 1024 * 1024
CPU_SECONDS = 120
WAIT_SECONDS = 300
#: What an Office file may hold at most, whatever it unpacks to.
MAX_PARTS = 10_000
MAX_DIRECTORY = 4 * 1024 * 1024
#: One name or value in an XML part.
MAX_TOKEN = 16 * 1024 * 1024
#: One group of objects in a PDF.
MAX_OBJECTS = 32 * 1024 * 1024
MAX_BOXES = 1_000_000

NAMES = {"docx": "a Word document", "pptx": "a PowerPoint presentation", "xlsx": "an Excel workbook",
         "pdf": "a PDF file", "png": "a PNG picture", "jpg": "a JPEG picture", "mp4": "an MP4 video",
         "txt": "a text file", "vtt": "a WebVTT caption file", "srt": "an SRT caption file"}

DAMAGED = "The file is damaged or incomplete, so it could not be checked. Open it, save it again and send the new copy."
TOO_HARD = ("The file could not be checked: it is damaged, or built in a way that takes too long to "
            "read. Save a new copy and send that.")
TOO_BIG = "The file unpacks to more than {mb:,} MB, which is more than is accepted. Make its pictures smaller."
LOCKED = ("The file is protected by a password or saved in an older Office format, so it cannot be checked. "
          "Remove the password, save it as a current Word, PowerPoint or Excel file, and send it again.")
MACROS = "The file carries macros, which are not accepted. Save a copy without macros and send that."
CONTROL = ("The file carries a control or an action that can start a program, which is not accepted. "
           "Remove it and send the file again.")
ADD_IN = "The file carries an Office add-in, which is not accepted. Remove the add-in and send the file again."
EMBEDDED = ("The file carries another file inside it, which is not accepted. Only the figures behind an "
            "ordinary chart may be inside. Remove the other file, or put a picture of it in its place.")
MEDIA = ("The file carries a sound or a video inside it, which is not accepted. Remove it, and send a "
         "video as a resource of its own.")
TEMPLATE = ("The file is linked to a template outside it, which is not accepted. In Word, open Document "
            "Template, choose the Normal template, save the file and send it again.")
OUTSIDE = ("The file loads something from outside itself, such as a linked picture, workbook, online video or "
           "data connection, which is not accepted. Put the content in the file, or break the link, and send it again.")
PDF_LOCKED = "The PDF is protected, so it cannot be checked. Save a copy without a password or restrictions and send that."
PDF_CODE = ("The PDF carries a script or an action that can start a program, which is not accepted. Print it to a "
            "new PDF and send that.")
PDF_EMBEDDED = ("The PDF carries another file, a sound or a video inside it, which is not accepted. Print it to a "
                "new PDF and send that.")
PDF_HIDDEN = ("Part of the PDF is packed in an unusual way, so it cannot be checked. Print it to a new PDF and "
              "send that.")
NOT_TEXT = "The file is not plain text. Save it as text in the UTF-8 encoding and send it again."
QUICKTIME = "The file is a QuickTime film, not an MP4 video. Export it as MP4 and send that."
NO_PICTURE = "The file holds no video picture. Send an MP4 video."


class Refused(Exception):
    """The file is not accepted. The words are for the person who sent it."""


def _not_the_type(kind: str, found: str = "") -> Refused:
    what = f" It is {NAMES[found]}." if found and found != kind else ""
    return Refused(f"The file's contents are not those of {NAMES[kind]}.{what} "
                   "Send it as the type it really is.")


class Budget:
    """What the file may unpack to, counted as it is unpacked: what an archive
    says of its own size is not believed."""

    def __init__(self, limit: int) -> None:
        self.limit = self.left = limit

    def refusal(self) -> Refused:
        return Refused(TOO_BIG.format(mb=max(1, self.limit // (1024 * 1024))))

    def take(self, n: int) -> None:
        self.left -= n
        if self.left < 0:
            raise self.refusal()


_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_PROGRAMS = (b"MZ", b"\x7fELF", _OLE, b"PK\x03\x04", b"#!", b"Rar!", b"7z\xbc\xaf", b"\xca\xfe\xba\xbe",
             b"\xcf\xfa\xed\xfe", b"%PDF-", b"{\\rtf")


def _sniff(head: bytes) -> str:
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    return "mp4" if head[4:8] == b"ftyp" else ""


# --- Word, PowerPoint and Excel -------------------------------------------------------------

_MAIN = {"docx": "wordprocessingml.document.main+xml", "pptx": "presentationml.presentation.main+xml",
         "xlsx": "spreadsheetml.sheet.main+xml"}
_CHARTS = ("drawingml.chart+xml", "ms-office.chartex+xml")
_PICTURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF8", b"BM", b"II*\x00", b"MM\x00*", b"II\xbc",
             b"\xd7\xcd\xc6\x9a", b"\x01\x00\x09\x00", b"\x02\x00\x09\x00", b"\x00\x00\x01\x00")
_FIELD = re.compile(r'(?:^|\n)[\s"]*DDE(?:AUTO)?\b', re.I)
_CONTENT_TYPES = "[content_types].xml"


def _xml(pieces: Any, start: Optional[Callable] = None, text: Optional[Callable] = None,
         end: Optional[Callable] = None) -> None:
    """Read one XML part. A document type is refused where it starts, so no
    entity is ever defined, expanded or fetched."""
    p = expat.ParserCreate(namespace_separator=" ")

    def doctype(*_: Any) -> None:
        raise Refused(DAMAGED)

    p.StartDoctypeDeclHandler = doctype
    p.StartElementHandler, p.CharacterDataHandler, p.EndElementHandler = start, text, end
    fed = 0
    try:
        for piece in pieces:
            p.Parse(piece, False)
            fed += len(piece)
            if fed - max(p.CurrentByteIndex, 0) > MAX_TOKEN:
                raise Refused(TOO_HARD)
        p.Parse(b"", True)
    except expat.ExpatError:
        raise Refused(DAMAGED) from None


def _local(name: str) -> str:
    return name.rsplit(" ", 1)[-1]


class Office:
    """One Office file: an archive of parts, each with a declared type, tied
    together by relationships. Every part is read, whatever points at it."""

    def __init__(self, f: BinaryIO, kind: str, budget: Budget, inside: bool = False) -> None:
        self.kind, self.budget, self.inside = kind, budget, inside
        self.defaults: dict[str, str] = {}
        self.overrides: dict[str, str] = {}
        self.workbooks: set[str] = set()   # the figures behind a chart
        self.zip = self._open(f)
        self.parts = self._names()

    def _open(self, f: BinaryIO) -> zipfile.ZipFile:
        size = f.seek(0, os.SEEK_END)
        f.seek(0)
        head = f.read(16)
        if head.startswith(_OLE):
            raise Refused(LOCKED)
        if not head.startswith(b"PK\x03\x04") or size < 42:
            raise _not_the_type(self.kind, _sniff(head))
        # The directory is measured before it is read. Office writes it last,
        # with no comment and no 64-bit form.
        f.seek(size - 42)
        tail = f.read(42)
        if tail[20:24] != b"PK\x05\x06" or tail[-2:] != b"\0\0" or tail.startswith(b"PK\x06\x07"):
            raise Refused(DAMAGED)
        length, offset = struct.unpack("<II", tail[32:40])
        if length > MAX_DIRECTORY or offset + length != size - 22:
            raise Refused(DAMAGED)
        f.seek(0)
        return zipfile.ZipFile(f)

    def _names(self) -> dict[str, zipfile.ZipInfo]:
        infos = self.zip.infolist()
        if not 0 < len(infos) <= MAX_PARTS or min(i.header_offset for i in infos) != 0:
            raise Refused(DAMAGED)
        parts: dict[str, zipfile.ZipInfo] = {}
        for i in infos:
            name = i.orig_filename.lower()
            pieces = name.rstrip("/").split("/")
            if (len(name) > 255 or "\\" in name or ":" in name or not name.isprintable()
                    or any(x in ("", ".", "..") for x in pieces) or name in parts
                    or i.flag_bits & 0x1 or i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                raise Refused(DAMAGED)
            if name.endswith("/"):
                if i.file_size or i.compress_size > 2:
                    raise Refused(DAMAGED)
                continue
            parts[name] = i
        if sum(i.file_size for i in parts.values()) > self.budget.left:
            raise self.budget.refusal()
        return parts

    def pieces(self, name: str) -> Any:
        with self.zip.open(self.parts[name]) as part:
            while piece := part.read(1 << 16):
                self.budget.take(len(piece))
                yield piece

    def type_of(self, name: str) -> str:
        return self.overrides.get(name) or self.defaults.get(name.rpartition(".")[2] if "." in name else "", "")

    # -- the rules

    def check(self) -> None:
        if _CONTENT_TYPES not in self.parts or "_rels/.rels" not in self.parts:
            raise _not_the_type(self.kind)
        self._types()
        main = ""
        for name in self.parts:
            if name.endswith(".rels"):
                main = self._relationships(name) or main
        said = self.type_of(main)
        if main not in self.parts or not said.endswith(_MAIN[self.kind]):
            found = next((k for k, v in _MAIN.items() if said.endswith(v)), "")
            raise _not_the_type(self.kind, found)
        for name in self.parts:
            if name != _CONTENT_TYPES and not name.endswith(".rels"):
                self._part(name)

    def _types(self) -> None:
        def start(name: str, a: dict[str, str]) -> None:
            said = a.get("ContentType", "").strip().lower()
            if re.search(r"macro|vba", said):
                raise Refused(MACROS)
            if "activex" in said:
                raise Refused(CONTROL)
            if _local(name) == "Default":
                self.defaults[a.get("Extension", "").lower()] = said
            elif _local(name) == "Override":
                self.overrides[a.get("PartName", "").lower().lstrip("/")] = said

        _xml(self.pieces(_CONTENT_TYPES), start)

    def _relationships(self, name: str) -> str:
        """Hold a part's relationships to the rules. Answers the main part, when
        these are the file's own."""
        folder, _, file = name.rpartition("/")
        if posixpath.basename(folder) != "_rels":
            raise Refused(DAMAGED)
        base = posixpath.dirname(folder)
        source = posixpath.join(base, file[:-len(".rels")]) if file != ".rels" else ""
        main = ""

        def start(tag: str, a: dict[str, str]) -> None:
            nonlocal main
            if _local(tag) != "Relationship":
                return
            what = a.get("Type", "").rstrip("/").rpartition("/")[2].lower()
            target, mode = a.get("Target", ""), a.get("TargetMode", "Internal").lower()
            if re.search(r"vba|macrosheet|dialogsheet", what):
                raise Refused(MACROS)
            if what == "control" or "activex" in what:
                raise Refused(CONTROL)
            if "webextension" in what:
                raise Refused(ADD_IN)
            if what == "attachedtemplate":
                raise Refused(TEMPLATE)
            if what in ("externallink", "connections"):
                raise Refused(OUTSIDE)
            if mode != "internal":
                # A web link in the text is ordinary. Nothing else may point outside.
                if what != "hyperlink":
                    raise Refused(OUTSIDE)
                if "settings" in self.type_of(source):
                    raise Refused(TEMPLATE)
                return
            if "://" in target or "\\" in target:
                raise Refused(OUTSIDE)
            if what in ("audio", "video", "media"):
                raise Refused(MEDIA)
            place = posixpath.normpath(posixpath.join("/", base, target)).lstrip("/").lower()
            if what == "package" and not self.inside and self.type_of(source).endswith(_CHARTS):
                self.workbooks.add(place)
            elif what in ("oleobject", "package", "afchunk", "subdocument"):
                raise Refused(EMBEDDED)
            if what == "officedocument" and not source:
                main = place

        _xml(self.pieces(name), start)
        return main

    def _part(self, name: str) -> None:
        said, ext = self.type_of(name), name.rpartition(".")[2]
        if name in self.workbooks and ext == "xlsx":
            return self._workbook(name)
        if said.endswith("xml") or "vmldrawing" in said or ext in ("xml", "vml", "svg"):
            return self._words(name)
        if said.startswith(("audio/", "video/")):
            raise Refused(MEDIA)
        pieces = self.pieces(name)
        head = next(pieces, b"")
        for _ in pieces:   # to the end: its true size, and its checksum
            pass
        picture = head.startswith(_PICTURES) or head[40:44] == b" EMF" or head[:4] == b"RIFF" and head[8:12] == b"WEBP"
        if said.startswith("image/") and (picture or not head):
            return
        if re.search(r"font|printersettings", said) and not head.startswith(_PROGRAMS):
            return
        raise Refused(EMBEDDED)

    def _words(self, name: str) -> None:
        if self.kind == "xlsx":   # nothing in a sheet is looked for, so it is only read
            return _xml(self.pieces(name))
        fields: list[str] = []
        reading = False

        def start(tag: str, a: dict[str, str]) -> None:
            nonlocal reading
            tag = _local(tag)
            reading = tag == "instrText"
            if tag == "fldChar":
                fields.append("\n")
            elif tag == "fldSimple":
                fields.append("\n" + next((v for k, v in a.items() if _local(k) == "instr"), ""))
            elif re.match(r"ppaction://(program|macro|ole)", a.get("action", ""), re.I):
                raise Refused(CONTROL)

        def text(s: str) -> None:
            if reading:
                fields.append(s)

        def end(_: str) -> None:
            nonlocal reading
            reading = False

        _xml(self.pieces(name), start, text, end)
        if _FIELD.search("".join(fields)):
            raise Refused(CONTROL)

    def _workbook(self, name: str) -> None:
        with tempfile.TemporaryFile() as f:
            for piece in self.pieces(name):
                f.write(piece)
            f.seek(0)
            try:
                Office(f, "xlsx", self.budget, inside=True).check()
            except Refused as exc:
                raise Refused(f"In the workbook behind a chart: {exc}") from None


# --- PDF ------------------------------------------------------------------------------------


def _name(*words: str) -> "re.Pattern[bytes]":
    """A PDF name, however its letters are written: ``/JS`` may be ``/#4AS``."""
    def letter(c: str) -> str:
        x = f"{ord(c):02x}"
        return "(?:" + c + "|#" + "".join(f"[{d}{d.upper()}]" if d.isalpha() else d for d in x) + ")"
    return re.compile(("/(" + "|".join("".join(map(letter, w)) for w in words) + r")(?![A-Za-z0-9#_.\-])").encode())


_PDF_CODE = _name("JavaScript", "Launch", "XFA")
_PDF_FILES = _name("EmbeddedFile", "EmbeddedFiles", "RichMedia", "Movie", "Sound")
_PDF_LOCK = _name("Encrypt")
_PDF_GROUP = _name("ObjStm")
_PDF_GROUPLIKE = _name("ObjStm", "First")
_PDF_PAGE = re.compile(rb"/Type\s{0,8}/Page(?![A-Za-z])")
_PDF_MARK = re.compile(rb"(?<!end)(?:(obj)(?![A-Za-z])|stream[ \t]{0,8}(?:\r\n|\n|\r))")


def _pdf_objects(data: Any, budget: Budget) -> Any:
    """The packed groups of objects, unpacked. Every group must be one this can
    unpack, or the file is refused: nothing is passed unseen."""
    seen, start = 0, 0
    for m in _PDF_MARK.finditer(data):
        if m[1]:
            start = m.end()
            continue
        begin, start = start, m.end()
        if not _PDF_GROUPLIKE.search(data, begin, m.start()):
            continue
        head = re.sub(rb"#([0-9A-Fa-f]{2})", lambda x: bytes.fromhex(x[1].decode()), data[begin:m.start()])
        seen += len(_PDF_GROUP.findall(data, begin, m.start()))
        if (head.count(b"/Filter") != 1 or re.search(rb"/Predictor\s*(?!1\b)", head)
                or not re.search(rb"/Filter\s*(?:/FlateDecode|\[\s*/FlateDecode\s*\])\s*[/>]", head)):
            raise Refused(PDF_HIDDEN)
        unpack, out, at = zlib.decompressobj(), bytearray(), m.end()
        while not unpack.eof:
            piece = data[at:at + 65536]
            if not piece:
                raise Refused(PDF_HIDDEN)
            at += len(piece)
            try:
                out += unpack.decompress(piece, MAX_OBJECTS + 1 - len(out))
            except zlib.error:
                raise Refused(PDF_HIDDEN) from None
            if len(out) > MAX_OBJECTS:
                raise Refused(PDF_HIDDEN)
        budget.take(len(out))
        yield bytes(out)
    if seen != sum(1 for _ in _PDF_GROUP.finditer(data)):
        raise Refused(PDF_HIDDEN)


def _pdf(data: Any, budget: Budget) -> int:
    """The number of pages, as far as it can be counted."""
    if not re.match(rb"%PDF-[12]\.\d", data):
        raise _not_the_type("pdf", _sniff(data[:16]))
    if data.rfind(b"%%EOF", max(0, len(data) - 1024)) < 0:
        raise Refused(DAMAGED)
    if _PDF_LOCK.search(data):
        raise Refused(PDF_LOCKED)

    def look(x: Any) -> int:
        if _PDF_CODE.search(x):
            raise Refused(PDF_CODE)
        if _PDF_FILES.search(x):
            raise Refused(PDF_EMBEDDED)
        return sum(1 for _ in _PDF_PAGE.finditer(x))

    return look(data) + sum(look(group) for group in _pdf_objects(data, budget))


# --- pictures -------------------------------------------------------------------------------


def _png(data: Any, budget: Budget) -> None:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise _not_the_type("png", _sniff(data[:16]))
    at, first, unpack, drawn = 8, True, zlib.decompressobj(), False
    while True:
        head = data[at:at + 8]
        if len(head) < 8:
            raise Refused(DAMAGED)
        length, what = struct.unpack(">I4s", head)
        end = at + 12 + length
        if end > len(data):
            raise Refused(DAMAGED)
        crc = zlib.crc32(what)
        for i in range(at + 8, end - 4, 1 << 20):
            piece = data[i:min(i + (1 << 20), end - 4)]
            crc = zlib.crc32(piece, crc)
            if what == b"IDAT":
                drawn = True
                while piece and not unpack.eof:
                    out = unpack.decompress(piece, 1 << 20)
                    budget.take(len(out))
                    piece = unpack.unconsumed_tail
        if crc != struct.unpack(">I", data[end - 4:end])[0] or first != (what == b"IHDR"):
            raise Refused(DAMAGED)
        if first:
            if length != 13:
                raise Refused(DAMAGED)
            wide, high, depth, colour = struct.unpack(">IIBB", data[16:26])
            _drawn_size(wide, high, max(1, {2: 3, 4: 2, 6: 4}.get(colour, 1) * depth // 8), budget)
            first = False
        at = end
        if what == b"IEND":
            if at != len(data) or not drawn or not unpack.eof:   # nothing may follow the picture
                raise Refused(DAMAGED)
            return


def _drawn_size(wide: int, high: int, each: int, budget: Budget) -> None:
    if not wide or not high:
        raise Refused(DAMAGED)
    if wide * high * each > budget.limit:
        raise budget.refusal()


_JPEG_MARK = re.compile(rb"\xff[^\x00\xd0-\xd7\xff]")


def _jpeg(data: Any, budget: Budget) -> None:
    if data[:3] != b"\xff\xd8\xff":
        raise _not_the_type("jpg", _sniff(data[:16]))
    at, sized, drawn = 2, False, False
    while True:
        # Between two scans, and inside one, the next marker is looked for.
        m = _JPEG_MARK.search(data, at)
        if m is None or (not drawn and data[at:m.start()].strip(b"\xff")):
            raise Refused(DAMAGED)
        mark, at = data[m.start() + 1], m.end()
        if mark == 0xD9:
            if not (sized and drawn):
                raise Refused(DAMAGED)
            return   # phones add more after the picture; a viewer never reads it
        length = int.from_bytes(data[at:at + 2], "big")
        if length < 2 or at + length > len(data):
            raise Refused(DAMAGED)
        if 0xC0 <= mark <= 0xCF and mark not in (0xC4, 0xC8, 0xCC):
            if length < 8:
                raise Refused(DAMAGED)
            high, wide, colours = struct.unpack(">HHB", data[at + 3:at + 8])
            _drawn_size(wide, high, max(1, colours), budget)
            sized = True
        drawn = drawn or mark == 0xDA
        at += length


# --- transcripts ----------------------------------------------------------------------------


def _text(f: BinaryIO, kind: str) -> None:
    decode, head, arrow, first = codecs.getincrementaldecoder("utf-8-sig")(), "", False, True
    before = ""
    while True:
        piece = f.read(1 << 16)
        if first and piece.startswith(_PROGRAMS):
            raise Refused(NOT_TEXT)
        first = False
        try:
            text = decode.decode(piece, not piece)
        except UnicodeDecodeError:
            raise Refused(NOT_TEXT) from None
        if re.search(r"[\x00-\x08\x0e-\x1f\x7f]", text):
            raise Refused(NOT_TEXT)
        head = (head + text)[:16] if len(head) < 16 else head
        arrow = arrow or "-->" in before + text
        before = text[-2:]
        if not piece:
            break
    if not head.strip() and kind == "txt":
        raise Refused(DAMAGED)
    if kind == "vtt" and not re.match(r"WEBVTT(?:\s|$)", head) or kind == "srt" and not arrow:
        raise _not_the_type(kind)


# --- video ----------------------------------------------------------------------------------


class Video:
    """An MP4's structure, read as the bytes go past; the film itself is only
    counted, never kept. Feed it every byte in order, then :meth:`finish`."""

    INSIDE = (b"moov", b"trak", b"mdia")   # each in the one before it

    def __init__(self, size: int) -> None:
        self.size, self.at, self.skip, self.boxes = size, 0, 0, 0
        self.ends = [size]        # where each open box ends
        self.head = b""           # the start of the box being opened
        self.found: set[bytes] = set()

    def feed(self, piece: bytes) -> None:
        i = 0
        while i < len(piece):
            if self.skip:
                n = min(self.skip, len(piece) - i)
                self.skip -= n
            else:
                n = min(self._need() - len(self.head), len(piece) - i)
                self.head += piece[i:i + n]
            i += n
            self.at += n
            if self.head and len(self.head) == self._need():
                self._opened(self.head)
                self.head = b""

    def _need(self) -> int:
        """How much of a box is read: its size and type, the longer size, and a
        little of the two boxes that say what the file is."""
        if len(self.head) < 8:
            return 8
        return ((16 if self.head[:4] == b"\0\0\0\x01" else 8)
                + {b"ftyp": 4, b"hdlr": 12}.get(self.head[4:8], 0))

    def _opened(self, h: bytes) -> None:
        begin = self.at - len(h)
        while len(self.ends) > 1 and begin >= self.ends[-1]:
            self.ends.pop()
        size, what = struct.unpack(">I4s", h[:8])
        rest = h[8:]
        if size == 1:
            size, rest = int.from_bytes(h[8:16], "big"), h[16:]
        elif size == 0 and len(self.ends) == 1:
            size = self.size - begin   # to the end of the file
        if not self.boxes:
            if what != b"ftyp":
                raise _not_the_type("mp4", _sniff(h))
            if rest.startswith(b"qt  "):
                raise Refused(QUICKTIME)
        self.boxes += 1
        end, deep = begin + size, len(self.ends)
        if (size < len(h) or end > self.ends[-1] or self.boxes > MAX_BOXES
                or not all(32 <= c < 127 or c == 0xA9 for c in what)):
            raise Refused(DAMAGED)
        if deep == 1:
            self.found.add(what)
        elif deep == 4 and what == b"hdlr":
            self.found.add(rest[8:12])
        if deep <= 3 and what == self.INSIDE[deep - 1]:
            self.ends.append(end)
        else:
            self.skip = size - len(h)

    def finish(self) -> None:
        if not self.boxes:
            raise _not_the_type("mp4")
        if self.at != self.size or self.skip or self.head or not {b"moov", b"mdat"} <= self.found:
            raise Refused(DAMAGED)
        if b"vide" not in self.found:
            raise Refused(NO_PICTURE)


# --- the words of a file, for its summary ---------------------------------------------------


class _Enough(Exception):
    pass


def _words_of(path: str, kind: str, budget: Budget, most: int) -> dict[str, Any]:
    """The text of a file that passed: ``text``, and ``cut`` when there was
    more than ``most`` characters. For a PDF, its ``pages``."""
    if kind == "pdf":
        with open(path, "rb") as f:
            return {"text": "", "cut": False, "pages": _pdf(_mapped(f), budget)}
    if kind in ("txt", "vtt", "srt"):
        with open(path, encoding="utf-8-sig", newline=None) as f:
            text = f.read(most + 1)
        return {"text": text[:most], "cut": len(text) > most}
    out: list[str] = []
    size = 0

    def add(s: str) -> None:
        nonlocal size
        out.append(s)
        size += len(s)
        if size > most:
            raise _Enough

    with open(path, "rb") as f:
        o = Office(f, kind, budget)
        for title, name in _reading_order(o):
            reading = False

            def start(tag: str, a: dict[str, str]) -> None:
                nonlocal reading
                tag = _local(tag)
                reading = tag == "t"
                if tag == "sheet" and a.get("name"):
                    add(f"Sheet: {a['name']}\n")

            def text(s: str) -> None:
                if reading:
                    add(s)

            def end(tag: str) -> None:
                nonlocal reading
                reading = False
                if _local(tag) in ("p", "si"):
                    add("\n")
                elif _local(tag) in ("tab", "tc", "br"):
                    add(" ")

            try:
                if title:
                    add(f"\n{title}\n")
                _xml(o.pieces(name), start, text, end)
            except _Enough:
                return {"text": "".join(out)[:most], "cut": True}
    return {"text": "".join(out), "cut": False}


def _reading_order(o: Office) -> list[tuple[str, str]]:
    if o.kind == "docx":
        wanted = [("", "word/document.xml")]
    elif o.kind == "xlsx":
        wanted = [("", "xl/workbook.xml"), ("", "xl/sharedstrings.xml")]
    else:
        slides = sorted(int(m[1]) for n in o.parts if (m := re.fullmatch(r"ppt/slides/slide(\d{1,6})\.xml", n)))
        wanted = [x for n in slides for x in ((f"Slide {n}", f"ppt/slides/slide{n}.xml"),
                                              (f"Notes {n}", f"ppt/notesslides/notesslide{n}.xml"))]
    return [(title, name) for title, name in wanted if name in o.parts]


# --- the process of its own -----------------------------------------------------------------


def _mapped(f: BinaryIO) -> mmap.mmap:
    """The file as bytes that stay on the disk until they are looked at. Never
    closed here: a search that was cut short still points into it."""
    return mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)


def look(path: str, kind: str, limit: int) -> None:
    """Hold one file to the rules, here and now. :func:`check` is the safe way."""
    budget = Budget(limit)
    try:
        with open(path, "rb") as f:
            if kind in _MAIN:
                Office(f, kind, budget).check()
            elif kind in ("txt", "vtt", "srt"):
                _text(f, kind)
            elif kind in ("pdf", "png", "jpg"):
                {"pdf": _pdf, "png": _png, "jpg": _jpeg}[kind](_mapped(f), budget)
            else:
                raise Refused(DAMAGED)
    except (zipfile.BadZipFile, zlib.error, EOFError, struct.error, ValueError, NotImplementedError):
        raise Refused(DAMAGED) from None


def _limits(size: int, limit: int) -> None:
    import resource

    for what, most in ((resource.RLIMIT_AS, MEMORY + size), (resource.RLIMIT_CPU, CPU_SECONDS),
                       (resource.RLIMIT_FSIZE, limit), (resource.RLIMIT_CORE, 0)):
        hard = resource.getrlimit(what)[1]
        most = most if hard == resource.RLIM_INFINITY else min(most, hard)
        resource.setrlimit(what, (most, most))
    os.nice(19)


def main(argv: list[str]) -> int:
    job, kind, path, limit, most = argv[0], argv[1], argv[2], int(argv[3]), int(argv[4])
    try:
        _limits(os.path.getsize(path), limit)
        if job == "text":
            answer = _words_of(path, kind, Budget(limit), most)
        else:
            look(path, kind, limit)
            answer = {}
        answer["message"] = ""
    except Refused as exc:
        answer = {"message": str(exc)}
    except BaseException as exc:  # noqa: BLE001 — whatever a file does here, it is refused
        print(type(exc).__name__, file=sys.stderr)
        answer = {"message": TOO_HARD}
    print(json.dumps(answer))
    return 0


async def _apart(job: str, path: str, kind: str, limit: int, most: int = 0) -> dict[str, Any]:
    import asyncio

    process = await asyncio.create_subprocess_exec(
        sys.executable, "-I", os.path.abspath(__file__), job, kind, path, str(int(limit)), str(most),
        env={"TMPDIR": tempfile.gettempdir()}, stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        out, _ = await asyncio.wait_for(process.communicate(), WAIT_SECONDS)
        answer = json.loads(out)
        return answer if isinstance(answer.get("message"), str) else {"message": TOO_HARD}
    except (asyncio.TimeoutError, ValueError, AttributeError):   # stopped by a limit, or no answer
        return {"message": TOO_HARD}
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()


async def check(path: str, kind: str, limit: int) -> None:
    """Hold one file to the rules, in a process of its own. ``kind`` is the
    ending of its type, and ``limit`` the bytes it may unpack to. Raises
    :class:`Refused`; an ``OSError`` means it could not be tried."""
    if message := (await _apart("check", path, kind, limit))["message"]:
        raise Refused(message)


async def words(path: str, kind: str, limit: int, most: int) -> dict[str, Any]:
    """:func:`_words_of`, in a process of its own."""
    answer = await _apart("text", path, kind, limit, most)
    if answer["message"]:
        raise Refused(answer["message"])
    return answer


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
