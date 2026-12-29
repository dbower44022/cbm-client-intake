"""What an uploaded file may be (#158, ruling RD4, task 4): the rules of
``central/resources/checks.py``, each held to a file that breaks it."""

from __future__ import annotations

import asyncio
import io
import re
import struct
import time
import tracemalloc
import zipfile
import zlib

import pytest

from central.resources import checks, files
from central.resources.checks import Refused

MB = 1024 * 1024
LIMIT = 20 * MB
OX = "application/vnd.openxmlformats-officedocument."
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
MAIN = {"docx": ("word/document.xml", OX + "wordprocessingml.document.main+xml"),
        "pptx": ("ppt/presentation.xml", OX + "presentationml.presentation.main+xml"),
        "xlsx": ("xl/workbook.xml", OX + "spreadsheetml.sheet.main+xml")}


# --- files made here --------------------------------------------------------------------------


def rels(*items) -> bytes:
    """``(type, target)`` or ``(type, target, "External")``."""
    out = "".join(f'<Relationship Id="r{n}" Type="{i[0] if "://" in i[0] else REL + i[0]}" Target="{i[1]}"'
                  + (f' TargetMode="{i[2]}"' if len(i) > 2 else "") + "/>" for n, i in enumerate(items))
    return ('<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
            f'relationships">{out}</Relationships>').encode()


def office(kind="docx", parts=None, types=None, main=None, body=None, root=(), defaults=None) -> bytes:
    """A small Office file. ``parts``: more parts; ``types``: their types."""
    name, said = MAIN[kind]
    defaults = {"rels": "application/vnd.openxmlformats-package.relationships+xml", "xml": "application/xml",
                "png": "image/png", "xlsx": OX + "spreadsheetml.sheet", **(defaults or {})}
    overrides = {name: main or said, **(types or {})}
    listed = ("".join(f'<Default Extension="{k}" ContentType="{v}"/>' for k, v in defaults.items())
              + "".join(f'<Override PartName="/{k}" ContentType="{v}"/>' for k, v in overrides.items()))
    everything = {
        "[Content_Types].xml": '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/'
                               f'package/2006/content-types">{listed}</Types>',
        "_rels/.rels": rels(("officeDocument", name), *root),
        name: body or f"<w:document {W}><w:body><w:p><w:r><w:t>Hello</w:t></w:r></w:p></w:body></w:document>",
        **(parts or {})}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in everything.items():
            z.writestr(k, v)
    return out.getvalue()


def png(wide=4, high=4, more=b"", data=None) -> bytes:
    def chunk(what, body):
        return struct.pack(">I", len(body)) + what + body + struct.pack(">I", zlib.crc32(what + body))
    data = zlib.compress((b"\0" + b"\0" * wide * 3) * high) if data is None else data
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", wide, high, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", data) + chunk(b"IEND", b"") + more)


def jpeg(wide=16, high=16, more=b"") -> bytes:
    def part(mark, body):
        return b"\xff" + bytes([mark]) + struct.pack(">H", len(body) + 2) + body
    return (b"\xff\xd8" + part(0xE0, b"JFIF\0\1\1\0\0\1\0\1\0\0")
            + part(0xC0, struct.pack(">BHHB", 8, high, wide, 1) + b"\1\x11\0")
            + part(0xDA, b"\1\1\0\0\x3f\0") + b"\x12\xff\0\x34\xff\xd0\x56" + b"\xff\xd9" + more)


def pdf(*objects: bytes, tail=b"") -> bytes:
    body = b"".join(b"%d 0 obj\n%s\nendobj\n" % (n + 3, o) for n, o in enumerate(objects))
    return (b"%PDF-1.7\n1 0 obj\n<</Type/Catalog/Pages 2 0 R/OpenAction[3 0 R/Fit]>>\nendobj\n"
            b"2 0 obj\n<</Type/Pages/Count 1/Kids[3 0 R]>>\nendobj\n3 0 obj\n<</Type /Page>>\nendobj\n"
            + body + b"trailer<</Root 1 0 R" + tail + b">>\nstartxref\n0\n%%EOF\n")


def group(inside: bytes, how=b"/Filter/FlateDecode", packed=None, kind=b"/Type/ObjStm") -> bytes:
    data = zlib.compress(inside) if packed is None else packed
    return b"<<" + kind + b"/N 1/First 4" + how + b"/Length %d>>stream\n" % len(data) + data + b"\nendstream"


def box(what: bytes, body: bytes = b"") -> bytes:
    return struct.pack(">I", len(body) + 8) + what + body


def hdlr(kind=b"vide") -> bytes:
    return box(b"hdlr", b"\0" * 8 + kind + b"\0" * 12)


def moov(kind=b"vide") -> bytes:
    return box(b"moov", box(b"mvhd", b"\0" * 100) + box(b"trak", box(b"tkhd", b"\0" * 84)
                                                         + box(b"mdia", box(b"mdhd", b"\0" * 24) + hdlr(kind))))


FTYP = box(b"ftyp", b"isom\0\0\2\0isommp41")


def chart(workbook=None, target="../embeddings/Sheet1.xlsx", source="chart", what="package") -> dict:
    """A presentation's parts with an ordinary chart, its figures in a workbook."""
    name = f"ppt/{source}s/{source}1.xml"
    return {"parts": {name: "<c:chartSpace xmlns:c='c'/>", "ppt/embeddings/Sheet1.xlsx": workbook or office("xlsx"),
                      f"ppt/{source}s/_rels/{source}1.xml.rels": rels((what, target))},
            "types": {name: OX + ("drawingml.chart+xml" if source == "chart" else "presentationml.slide+xml")}}


def verdict(tmp_path, data: bytes, kind: str, limit: int = LIMIT) -> str:
    """The refusal's words, or "" for a file that passes: here, in this process."""
    path = tmp_path / "file"
    path.write_bytes(data)
    try:
        checks.look(str(path), kind, limit)
    except Refused as exc:
        return str(exc)
    return ""


def apart(tmp_path, data: bytes, kind: str, limit: int = LIMIT) -> str:
    """The same, as the worker asks it: in a process of its own."""
    path = tmp_path / "file"
    path.write_bytes(data)
    try:
        asyncio.run(checks.check(str(path), kind, limit))
    except Refused as exc:
        return str(exc)
    return ""


def film(data: bytes, step: int = 7) -> str:
    try:
        v = checks.Video(len(data))
        for i in range(0, len(data), step):
            v.feed(data[i:i + step])
        v.finish()
    except Refused as exc:
        return str(exc)
    return ""


# --- what is accepted -------------------------------------------------------------------------

GOOD = {
    "docx": office(),
    "docx with pictures, a web link and a template of its own": office(parts={
        "word/media/image1.png": png(), "docProps/thumbnail.jpeg": jpeg(),
        "word/_rels/document.xml.rels": rels(("image", "media/image1.png"), ("settings", "settings.xml"),
                                             ("hyperlink", "https://example.org/", "External")),
        "word/settings.xml": f"<w:settings {W}/>"}, defaults={"jpeg": "image/jpeg"}),
    "docx with an ordinary field": office(body=(
        f'<w:document {W}><w:fldSimple w:instr=" PAGE "/><w:fldChar/><w:instrText> HYPERLINK "https://example.org/'
        'DDE/x"</w:instrText><w:fldChar/></w:document>')),
    "pptx": office("pptx"),
    "pptx with an ordinary chart": office("pptx", **chart()),
    "xlsx": office("xlsx"),
    "xlsx with a printer's settings": office("xlsx", parts={"xl/printerSettings/printerSettings1.bin": b"P\0r\0"},
                                             defaults={"bin": OX + "spreadsheetml.printerSettings"}),
    "pdf": pdf(), "pdf with packed objects": pdf(group(b"3 0 <</Type/Font>>")),
    "png": png(), "jpg": jpeg(), "jpg with a phone's addition": jpeg(more=b"\0phone data"),
    "txt": "Welcome — bienvenue\r\n\tto the course".encode(), "vtt": b"\xef\xbb\xbfWEBVTT\n\n00:01.000 --> 00:02.000\nHi",
    "srt": b"1\r\n00:00:01,000 --> 00:00:02,000\r\nHi",
}


@pytest.mark.parametrize("name", GOOD)
def test_an_ordinary_file_of_each_type_passes(tmp_path, name):
    kind = name.split()[0]
    assert verdict(tmp_path, GOOD[name], kind) == ""
    assert apart(tmp_path, GOOD[name], kind) == ""


def test_every_accepted_type_has_a_check():
    kinds = {next(k for k, v in files.TYPES.items() if v == t) for t in files.TYPES.values()}
    assert kinds == set(checks.NAMES) == {n.split()[0] for n in GOOD} | {"mp4"}


def test_real_workbooks_with_a_chart_and_a_picture_pass(tmp_path):
    """Made by a library, not by this test's own idea of a workbook."""
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference

    book = Workbook()
    for n in range(5):
        book.active.append([n, n * n])
    c = BarChart()
    c.add_data(Reference(book.active, min_col=2, min_row=1, max_row=5))
    book.active.add_chart(c, "D2")
    book.active["A9"].hyperlink = "https://example.org/"
    book.save(tmp_path / "real.xlsx")
    data = (tmp_path / "real.xlsx").read_bytes()
    assert verdict(tmp_path, data, "xlsx") == ""
    assert verdict(tmp_path, office("pptx", **chart(data)), "pptx") == ""


# --- Office files that are refused -------------------------------------------------------------

EXE = b"MZ\x90\0" + b"\0" * 200
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 200


def doc_rel(*items, **more):
    return office(parts={"word/_rels/document.xml.rels": rels(*items), **more})


def word(body):
    return office(body=f"<w:document {W}>{body}</w:document>")


BAD = {
    # macros
    "a macro document renamed": ("docx", office(main="application/vnd.ms-word.document.macroEnabled.main+xml"), "MACROS"),
    "a macro part": ("docx", office(parts={"word/vbaProject.bin": OLE},
                                    defaults={"bin": "application/vnd.ms-office.vbaProject"}), "MACROS"),
    "a macro part under another type": ("docx", doc_rel(
        ("http://schemas.microsoft.com/office/2006/relationships/vbaProject", "x.xml"), **{"word/x.xml": "<a/>"}), "MACROS"),
    "an old macro sheet": ("xlsx", office("xlsx", parts={"xl/_rels/workbook.xml.rels": rels(
        ("http://schemas.microsoft.com/office/2006/relationships/xlMacrosheet", "macrosheets/sheet1.xml"))}), "MACROS"),
    # programs, controls, add-ins
    "a program inside": ("docx", office(parts={"word/embeddings/setup.exe": EXE}), "EMBEDDED"),
    "a program called a picture": ("docx", office(parts={"word/media/image1.png": EXE}), "EMBEDDED"),
    "a program called a font": ("docx", office(parts={"word/fonts/a.ttf": EXE},
                                               defaults={"ttf": "application/x-font-ttf"}), "EMBEDDED"),
    "a program called a printer's settings": ("xlsx", office("xlsx", parts={"xl/p.bin": OLE}, defaults={
        "bin": OX + "spreadsheetml.printerSettings"}), "EMBEDDED"),
    "a file of no type": ("docx", office(parts={"word/readme.js": b"alert(1)"}), "EMBEDDED"),
    "an embedded object": ("docx", doc_rel(("oleObject", "embeddings/a.bin")), "EMBEDDED"),
    "another document inside": ("docx", doc_rel(("aFChunk", "other.xml")), "EMBEDDED"),
    "a control": ("docx", doc_rel(("control", "activeX/activeX1.xml")), "CONTROL"),
    "a button that starts a program": ("pptx", office("pptx", body=(
        "<p:s xmlns:p='p' xmlns:a='a'><a:hlinkClick action='ppaction://program'/></p:s>")), "CONTROL"),
    "a field that starts a program": ("docx", word("<w:fldSimple w:instr=' DDEAUTO c:\\\\x '/>"), "CONTROL"),
    "that field in pieces": ("docx", word(
        "<w:fldChar/><w:instrText> DD</w:instrText><w:r/><w:instrText>E cmd</w:instrText><w:fldChar/>"), "CONTROL"),
    "an add-in": ("docx", office(root=[("http://schemas.microsoft.com/office/2011/relationships/"
                                        "webextensiontaskpanes", "x.xml")]), "ADD_IN"),
    "a film inside": ("pptx", office("pptx", parts={"ppt/media/m.mp4": FTYP}, defaults={"mp4": "video/mp4"}), "MEDIA"),
    # outside
    "an outside template": ("docx", office(parts={
        "word/settings.xml": f"<w:settings {W}/>", "word/_rels/settings.xml.rels": rels(
            ("attachedTemplate", "https://bad.example/t.dotm", "External"))}), "TEMPLATE"),
    "that template called a web link": ("docx", office(parts={
        "word/settings.xml": f"<w:settings {W}/>", "word/_rels/settings.xml.rels": rels(
            ("hyperlink", "https://bad.example/t.dotm", "External"))},
        types={"word/settings.xml": OX + "wordprocessingml.settings+xml"}), "TEMPLATE"),
    "a linked picture": ("docx", doc_rel(("image", "https://bad.example/a.png", "External")), "OUTSIDE"),
    "a linked picture called internal": ("docx", doc_rel(("image", "https://bad.example/a.png")), "OUTSIDE"),
    "a linked workbook": ("xlsx", office("xlsx", parts={"xl/_rels/workbook.xml.rels": rels(
        ("externalLink", "externalLinks/externalLink1.xml"))}), "OUTSIDE"),
    "a data connection": ("xlsx", office("xlsx", parts={"xl/_rels/workbook.xml.rels": rels(
        ("connections", "connections.xml"))}), "OUTSIDE"),
    # the type
    "a presentation called a document": ("docx", office("pptx"), "It is a PowerPoint presentation."),
    "a template called a document": ("docx", office(main=OX + "wordprocessingml.template.main+xml"), "not those of"),
    "a PDF called a document": ("docx", pdf(), "It is a PDF file."),
    "an archive of anything": ("docx", None, "not those of"),
    "an old document": ("docx", OLE, "LOCKED"),
    # tricks
    "a path out": ("docx", office(parts={"../../etc/x.xml": "<a/>"}), "DAMAGED"),
    "a path from the root": ("docx", office(parts={"/etc/x.xml": "<a/>"}), "DAMAGED"),
    "a Windows path": ("docx", office(parts={"word\\x.xml": "<a/>"}), "DAMAGED"),
    "two parts of one name": ("docx", office(parts={"word/A.xml": "<a/>", "word/a.xml": "<b/>"}), "DAMAGED"),
    "a program before the archive": ("docx", EXE + office(), "not those of"),
    "something after the archive": ("docx", office() + b"x", "DAMAGED"),
    "an archive with a comment": ("docx", office()[:-2] + b"\x01\0x", "DAMAGED"),
    "another archive's head before the archive": ("docx", b"PK\3\4" + b"x" * 40 + office(), "DAMAGED"),
    "half a file": ("docx", office()[:-200], "DAMAGED"),
    "broken XML": ("docx", office(body="<a><b></a>"), "DAMAGED"),
    "a part that is not XML": ("docx", office(parts={"word/x.xml": EXE}), "DAMAGED"),
    "an entity": ("docx", office(body='<!DOCTYPE a [<!ENTITY b "c">]><a>&b;</a>'), "DAMAGED"),
    "an entity from a file": ("docx", office(body='<!DOCTYPE a [<!ENTITY b SYSTEM "file:///etc/passwd">]><a>&b;</a>'),
                              "DAMAGED"),
    # charts
    "a macro workbook behind a chart": ("pptx", office("pptx", **chart(office(
        "xlsx", main="application/vnd.ms-excel.sheet.macroEnabled.main+xml"))), "MACROS"),
    "a program behind a chart": ("pptx", office("pptx", **chart(EXE)), "In the workbook behind a chart"),
    "a workbook on a slide, not behind a chart": ("pptx", office("pptx", **chart(source="slide")), "EMBEDDED"),
    "a workbook nothing points at": ("pptx", office("pptx", **chart(target="../other.xlsx")), "EMBEDDED"),
    "a workbook inside the chart's workbook": ("pptx", office("pptx", **chart(office("xlsx", **{
        "parts": {k.replace("ppt/", "xl/"): v for k, v in chart()["parts"].items()},
        "types": {"xl/charts/chart1.xml": OX + "drawingml.chart+xml"}}))), "EMBEDDED"),
    # PDF
    "a PDF with a script": ("pdf", pdf(b"<</S/JavaScript/JS(app.alert(1))>>"), "PDF_CODE"),
    "a script spelled otherwise": ("pdf", pdf(b"<</S/J#61va#53cript/JS(x)>>"), "PDF_CODE"),
    "a script in a packed group": ("pdf", pdf(group(b"3 0 <</S/JavaScript/JS(x)>>")), "PDF_CODE"),
    "a group that does not say so": ("pdf", pdf(group(b"3 0 <</S/JavaScript>>", kind=b"")), "PDF_CODE"),
    "a PDF that starts a program": ("pdf", pdf(b"<</S/Launch/F(cmd.exe)>>"), "PDF_CODE"),
    "a PDF with a file inside": ("pdf", pdf(b"<</Type/EmbeddedFile>>"), "PDF_EMBEDDED"),
    "a protected PDF": ("pdf", pdf(tail=b"/Encrypt 9 0 R"), "PDF_LOCKED"),
    "a group packed twice": ("pdf", pdf(group(b"x", b"/Filter[/ASCIIHexDecode/FlateDecode]")), "PDF_HIDDEN"),
    "a group whose packing is elsewhere": ("pdf", pdf(group(b"x", b"/Filter 9 0 R")), "PDF_HIDDEN"),
    "a group with a false start": ("pdf", pdf(group(b"x", b"/Filter/FlateDecode/X(stream\n)/Type/ObjStm")), "PDF_HIDDEN"),
    "a group that does not unpack": ("pdf", pdf(group(b"", packed=b"garbage")), "PDF_HIDDEN"),
    "a group named elsewhere": ("pdf", pdf(b"/ObjStm"), "PDF_HIDDEN"),
    "a PDF cut short": ("pdf", pdf()[:-10], "DAMAGED"),
    "a web page called a PDF": ("pdf", b"<html><script>1</script>%PDF-1.7 %%EOF", "not those of"),
    # pictures and transcripts
    "a program called a PNG": ("png", EXE, "not those of"),
    "a JPEG called a PNG": ("png", jpeg(), "It is a JPEG picture."),
    "a PNG with more after it": ("png", png(more=b"PK\3\4"), "DAMAGED"),
    "a PNG with a wrong checksum": ("png", png()[:-6] + b"xx" + png()[-4:], "DAMAGED"),
    "a PNG cut short": ("png", png()[:60], "DAMAGED"),
    "a JPEG cut short": ("jpg", jpeg()[:-2], "DAMAGED"),
    "a JPEG with no picture": ("jpg", b"\xff\xd8\xff\xd9", "DAMAGED"),
    "a program called text": ("txt", EXE, "NOT_TEXT"),
    "bytes that are not text": ("txt", b"caf\xe9 au lait", "NOT_TEXT"),
    "a caption file of another kind": ("vtt", b"1\n00:00 --> 00:01\nHi", "not those of"),
    "an SRT with no times": ("srt", b"Hello", "not those of"),
}


@pytest.mark.parametrize("name", BAD)
def test_a_file_that_breaks_a_rule_is_refused_in_that_rules_words(tmp_path, name):
    kind, data, words = BAD[name]
    if data is None:
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            z.writestr("a.txt", "x")
        data = out.getvalue()
    words = getattr(checks, words, words)
    assert words in verdict(tmp_path, data, kind)
    assert words in apart(tmp_path, data, kind)


def test_every_refusal_says_what_to_do_and_no_two_rules_share_words():
    said = [checks.MACROS, checks.CONTROL, checks.ADD_IN, checks.EMBEDDED, checks.MEDIA, checks.TEMPLATE,
            checks.OUTSIDE, checks.LOCKED, checks.PDF_LOCKED, checks.PDF_CODE, checks.PDF_EMBEDDED,
            checks.PDF_HIDDEN, checks.NOT_TEXT, checks.QUICKTIME, checks.NO_PICTURE, checks.DAMAGED, checks.TOO_HARD]
    assert len(set(said)) == len(said)
    for s in said:
        assert re.search(r"\b(send|put|save)\b", s, re.I), s


# --- hostile files end in a refusal -------------------------------------------------------------


def bomb(mb: int, name="word/x.xml") -> bytes:
    return office(parts={name: b"<a>" + b" " * (mb * MB) + b"</a>"})


def test_a_file_that_unpacks_beyond_the_limit_is_refused(tmp_path):
    data = bomb(30)
    assert len(data) < 100_000
    assert "unpacks to more than 20 MB" in verdict(tmp_path, data, "docx")
    assert verdict(tmp_path, data, "docx", 40 * MB) == ""
    assert "unpacks to more than" in verdict(tmp_path, png(60_000, 60_000, data=b""), "png")
    assert "unpacks to more than" in verdict(tmp_path, png(data=zlib.compress(b"\0" * 30 * MB)), "png")
    assert "unpacks to more than" in verdict(tmp_path, jpeg(60_000, 60_000), "jpg")


def test_the_limit_counts_what_comes_out_and_not_what_the_archive_says(tmp_path):
    data = bomb(30)
    small, large = struct.pack("<I", 1000), struct.pack("<I", 30 * MB + 7)
    assert data.count(large) == 2
    assert verdict(tmp_path, data.replace(large, small), "docx") == checks.DAMAGED

    class Budget(checks.Budget):   # one that believes the sizes it is told
        def take(self, n):
            Budget.taken = getattr(Budget, "taken", 0) + n
            super().take(n)

    path = tmp_path / "file"
    path.write_bytes(data)
    with open(path, "rb") as f, pytest.raises(Refused, match="unpacks"):
        o = checks.Office(f, "docx", Budget(40 * MB))
        o.budget.limit = o.budget.left = LIMIT
        o.check()
    assert Budget.taken < LIMIT + MB, "it stops as soon as the limit is passed"


def test_the_workbook_behind_a_chart_counts_towards_the_same_limit(tmp_path):
    inner = office("xlsx", parts={"xl/a.xml": b"<a>" + b" " * (15 * MB) + b"</a>"})
    data = office("pptx", **{**chart(inner), "parts": {**chart(inner)["parts"],
                                                       "ppt/a.xml": b"<a>" + b" " * (15 * MB) + b"</a>"}})
    assert "unpacks to more than" in verdict(tmp_path, data, "pptx")


def test_too_many_parts_and_too_long_a_directory_are_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(checks, "MAX_PARTS", 10)
    assert verdict(tmp_path, office(parts={f"word/{n}.xml": "<a/>" for n in range(20)}), "docx") == checks.DAMAGED
    monkeypatch.undo()
    monkeypatch.setattr(checks, "MAX_DIRECTORY", 100)
    assert verdict(tmp_path, office(), "docx") == checks.DAMAGED


def test_an_enormous_name_in_xml_and_an_enormous_group_in_a_pdf_are_refused(tmp_path):
    data = office(body=b"<a b='" + b"x" * (40 * MB) + b"'/>")
    assert verdict(tmp_path, data, "docx", 100 * MB) == checks.TOO_HARD
    assert verdict(tmp_path, pdf(group(b"\0" * (40 * MB))), "pdf", 100 * MB) == checks.PDF_HIDDEN


@pytest.mark.parametrize("data, kind", [
    (b"%PDF-1.7\n" + b"stream\n" * 1_000_000 + b"%%EOF", "pdf"),
    (b"%PDF-1.7\n" + b"/First stream\n" * 500_000 + b"%%EOF", "pdf"),
    (b"%PDF-1.7\n" + b"1 0 obj" * 1_000_000 + b"%%EOF", "pdf"),
    (b"\xff\xd8\xff\xc0\x00\x0b\x08\x00\x10\x00\x10\x01\x01\x11\x00" + b"\xff\xda\x00\x02" * 1_000_000, "jpg"),
    (office(body=b"<a>" * 300_000), "docx"), (b"-->" * 2_000_000, "txt"),
], ids=["streams", "groups", "objects", "scans", "nesting", "arrows"])
def test_a_file_built_to_take_long_does_not(tmp_path, data, kind):
    began = time.monotonic()
    apart(tmp_path, data, kind)
    assert time.monotonic() - began < 15


def _script(tmp_path, monkeypatch, body):
    """The checking process, made to misbehave."""
    script = tmp_path / "bad.py"
    own = open(checks.__file__).read().split("if __name__ ==")[0]
    script.write_text(f"{own}\n\ndef look(path, kind, limit):\n    {body}\n\nsys.exit(main(sys.argv[1:]))\n")
    monkeypatch.setattr(checks, "__file__", str(script))


@pytest.mark.parametrize("body", ["x = b'x' * (2 ** 40)", "os.kill(os.getpid(), 11)", "1 / 0", "print('?')"],
                         ids=["memory", "crash", "a fault", "noise"])
def test_whatever_happens_in_the_checking_process_is_a_refusal(tmp_path, monkeypatch, body):
    _script(tmp_path, monkeypatch, body)
    assert apart(tmp_path, office(), "docx") == checks.TOO_HARD


def test_the_misbehaving_process_is_otherwise_the_real_one(tmp_path, monkeypatch):
    """So that the refusals above come from the fault and not from this test."""
    _script(tmp_path, monkeypatch, "return")
    assert apart(tmp_path, office(), "docx") == ""


def test_an_endless_check_is_stopped(tmp_path, monkeypatch):
    _script(tmp_path, monkeypatch, "import time; time.sleep(60)")
    monkeypatch.setattr(checks, "WAIT_SECONDS", 1)
    began = time.monotonic()
    assert apart(tmp_path, office(), "docx") == checks.TOO_HARD and time.monotonic() - began < 10


def test_the_checking_process_has_limits_and_none_of_our_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("RESOURCES_STORAGE_SECRET", "the-secret")
    _script(tmp_path, monkeypatch, "import resource; raise Refused(repr((dict(os.environ), "
            "resource.getrlimit(resource.RLIMIT_AS)[0], resource.getrlimit(resource.RLIMIT_CPU)[0], os.nice(0))))")
    said = apart(tmp_path, office(), "docx")
    assert "the-secret" not in said and "RESOURCES" not in said
    assert str(checks.MEMORY + len(office())) in said and said.endswith(f", {checks.CPU_SECONDS}, 19)")


# --- video ----------------------------------------------------------------------------------


@pytest.mark.parametrize("step", [1, 7, 10_000])
def test_a_video_passes_however_it_arrives(step):
    data = FTYP + moov() + box(b"free") + box(b"mdat", b"x" * 5000)
    assert film(data, step) == ""
    long = b"\0\0\0\1mdat" + struct.pack(">Q", 5016) + b"x" * 5000
    assert film(FTYP + long + moov(), step) == ""
    assert film(FTYP + moov() + b"\0\0\0\0mdat" + b"x" * 500, step) == "", "to the end of the file"


@pytest.mark.parametrize("data, words", [
    (EXE, "not those of"), (pdf(), "It is a PDF file."), (b"", "not those of"),
    (box(b"ftyp", b"qt  \0\0\0\0") + moov() + box(b"mdat"), checks.QUICKTIME),
    (FTYP + moov(b"soun") + box(b"mdat"), checks.NO_PICTURE),
    (FTYP + box(b"mdat", b"x" * 50), checks.DAMAGED), (FTYP + moov(), checks.DAMAGED),
    (FTYP + moov() + box(b"mdat", b"x" * 50)[:-1], checks.DAMAGED),
    (FTYP + moov() + box(b"mdat") + b"PK\3\4 and more", checks.DAMAGED),
    (FTYP + moov() + box(b"mdat") + b"xx", checks.DAMAGED),
    (FTYP + b"\0\0\0\2moov" + box(b"mdat"), checks.DAMAGED),
    (FTYP + box(b"moov", b"\0\0\xff\xfftrak") + box(b"mdat"), checks.DAMAGED),
], ids=str)
def test_what_is_not_a_video_is_refused(data, words):
    assert words in film(data)


def test_a_video_that_ends_early_is_refused():
    v = checks.Video(len(FTYP + moov()) + 5000)
    v.feed(FTYP + moov() + struct.pack(">I", 5000) + b"mdat")
    with pytest.raises(Refused, match="damaged"):
        v.finish()


# --- the words of a file ----------------------------------------------------------------------


def words(tmp_path, data, kind, most=1000):
    path = tmp_path / "file"
    path.write_bytes(data)
    return asyncio.run(checks.words(str(path), kind, LIMIT, most))


def test_the_words_of_each_type(tmp_path):
    assert words(tmp_path, office(), "docx")["text"] == "Hello\n"
    slide = "<p:s xmlns:p='p' xmlns:a='a'><a:p><a:t>{}</a:t></a:p></p:s>"
    deck = office("pptx", parts={f"ppt/slides/slide{n}.xml": slide.format(f"Text {n}") for n in (10, 2, 1)}
                  | {"ppt/notesSlides/notesSlide2.xml": slide.format("Say this")})
    assert words(tmp_path, deck, "pptx")["text"].split("\n") == [
        "", "Slide 1", "Text 1", "", "Slide 2", "Text 2", "", "Notes 2", "Say this", "", "Slide 10", "Text 10", ""]
    book = office("xlsx", body="<w xmlns='x'><sheets><sheet name='Budget'/></sheets></w>",
                  parts={"xl/sharedStrings.xml": "<sst xmlns='x'><si><t>Rent</t></si><si><t>Wages</t></si></sst>"})
    assert words(tmp_path, book, "xlsx")["text"] == "Sheet: Budget\nRent\nWages\n"
    assert words(tmp_path, GOOD["vtt"], "vtt")["text"].startswith("WEBVTT")
    assert words(tmp_path, pdf(), "pdf")["pages"] == 1
    cut = words(tmp_path, b"x" * 5000, "txt")
    assert cut["cut"] is True and len(cut["text"]) == 1000
    assert words(tmp_path, office(), "docx", 3) == {"text": "Hel", "cut": True, "message": ""}


def test_a_video_is_read_in_little_memory():
    data = FTYP + moov()
    size = len(data) + 16 + 2048 * MB
    v = checks.Video(size)
    v.feed(data + b"\0\0\0\1mdat" + struct.pack(">Q", 16 + 2048 * MB))
    piece = b"\0" * MB
    tracemalloc.start()
    for _ in range(2048):
        v.feed(piece)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    v.finish()
    assert peak < MB
