"""Hidden details taken out of a picture before it is stored or served (#88).

A phone writes the place a photo was taken, the camera and the time into the
file, and anyone who can open the picture can read them. Every photo the
applications accept or serve goes through :func:`clean`.

It works on the file's own structure and never re-compresses, so the picture
loses no quality and no imaging library is needed. It copies **only the parts
known to draw the picture**; anything else is left out, known or not (EXIF,
GPS, XMP, IPTC, comments, embedded thumbnails, a phone's second image or video
after the end). The one detail kept is which way up the picture goes, written
back as a fresh EXIF block holding nothing else.

A file that cannot be followed from start to end raises
:class:`UnreadablePicture` and is never passed on as it is: an upload is
refused with a reason, and a stored photo is shown as no photo.
"""

from __future__ import annotations

import base64
import binascii
import logging
import re
import struct
import zlib
from typing import Any, Optional

log = logging.getLogger(__name__)

UNREADABLE = ("This picture could not be read. Save it as a JPEG or PNG and "
              "choose it again.")


class UnreadablePicture(ValueError):
    """Not a JPEG, PNG, WebP or GIF that can be followed to its end."""

    def __init__(self) -> None:
        super().__init__(UNREADABLE)


# --- which way up -------------------------------------------------------------


def _orientation(tiff: bytes) -> int:
    """The EXIF orientation (1 to 8), or 1 when absent or unreadable."""
    if tiff.startswith(b"Exif\x00\x00"):
        tiff = tiff[6:]
    order = {b"II*\x00": "<", b"MM\x00*": ">"}.get(tiff[:4])
    if order is None:
        return 1
    try:
        (at,) = struct.unpack_from(order + "I", tiff, 4)
        (count,) = struct.unpack_from(order + "H", tiff, at)
        for i in range(count):
            tag, _kind, _n, value = struct.unpack_from(order + "HHIH", tiff, at + 2 + 12 * i)
            if tag == 0x0112:
                return value if 1 <= value <= 8 else 1
    except struct.error:
        pass
    return 1


def _only_orientation(value: int) -> bytes:
    """A TIFF block holding the orientation and nothing else."""
    return (b"MM\x00*" + struct.pack(">IH", 8, 1)
            + struct.pack(">HHIHH", 0x0112, 3, 1, value, 0) + struct.pack(">I", 0))


# --- JPEG ---------------------------------------------------------------------

# Frame headers, Huffman/arithmetic/quantisation tables, scan, line count,
# restart interval. (C8 is reserved.)
_JPEG_DRAWS = (set(range(0xC0, 0xD0)) - {0xC8}) | {0xDA, 0xDB, 0xDC, 0xDD}
# The end of a scan: a marker that is neither a stuffed byte nor a restart. Fill
# bytes before it stay with the scan, as the format allows. Never "\xff+": on a
# long run of them that takes the square of its length, and one small file made
# for it would hold the whole process for hours.
_SCAN_END = re.compile(rb"\xff[^\x00\xd0-\xd7\xff]")


def _jpeg(data: bytes) -> bytes:
    parts: list[bytes] = []
    jfif = b""
    turn = 1
    at, scans = 2, 0
    while True:
        at = data.find(b"\xff", at)
        while 0 <= at < len(data) and data[at] == 0xFF:
            at += 1
        if at < 0 or at >= len(data):
            if scans:  # cut short: browsers draw what is there, so keep it
                break
            raise UnreadablePicture()
        marker = data[at]
        at += 1
        if marker == 0xD9:
            break
        if marker == 0x00 or marker == 0x01 or 0xD0 <= marker <= 0xD8:
            continue
        if at + 2 > len(data):
            raise UnreadablePicture()
        (size,) = struct.unpack_from(">H", data, at)
        if size < 2 or at + size > len(data):
            raise UnreadablePicture()
        body = data[at + 2:at + size]
        at += size
        segment = b"\xff" + bytes([marker]) + struct.pack(">H", size) + body
        if marker == 0xE0 and body.startswith(b"JFIF\x00") and len(body) >= 14:
            # Without its thumbnail, which may show what was cropped away.
            jfif = b"\xff\xe0\x00\x10" + body[:12] + b"\x00\x00"
        elif marker == 0xE1 and body.startswith(b"Exif\x00\x00"):
            turn = turn if turn != 1 else _orientation(body)
        elif marker == 0xE2 and body.startswith(b"ICC_PROFILE\x00"):
            parts.append(segment)  # the colours
        elif marker == 0xEE and body.startswith(b"Adobe"):
            parts.append(segment[:2] + b"\x00\x0e" + body[:12])  # how colours are coded
        elif marker in _JPEG_DRAWS:
            parts.append(segment)
            if marker == 0xDA:
                scans += 1
                end = _SCAN_END.search(data, at)
                stop = end.start() if end else len(data)
                parts.append(data[at:stop])
                at = stop
    if not scans:
        raise UnreadablePicture()
    exif = b""
    if turn != 1:
        block = b"Exif\x00\x00" + _only_orientation(turn)
        exif = b"\xff\xe1" + struct.pack(">H", len(block) + 2) + block
    return b"\xff\xd8" + jfif + exif + b"".join(parts) + b"\xff\xd9"


# --- PNG ----------------------------------------------------------------------

_PNG_HEAD = b"\x89PNG\r\n\x1a\n"
_PNG_DRAWS = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM", b"sRGB",
              b"iCCP", b"cICP", b"mDCV", b"cLLI", b"sBIT", b"bKGD", b"pHYs",
              b"acTL", b"fcTL", b"fdAT"}


def _png(data: bytes) -> bytes:
    parts: list[bytes] = []
    turn = 1
    at, drawn, kind = len(_PNG_HEAD), False, b""
    while kind != b"IEND":
        if at + 12 > len(data):
            raise UnreadablePicture()
        (size,) = struct.unpack_from(">I", data, at)
        kind = data[at + 4:at + 8]
        end = at + 12 + size
        if end > len(data) or (not parts and kind != b"IHDR"):
            raise UnreadablePicture()
        if kind == b"eXIf":
            turn = _orientation(data[at + 8:at + 8 + size])
        elif kind in _PNG_DRAWS:
            parts.append(data[at:end])
            drawn = drawn or kind == b"IDAT"
        at = end
    if not drawn:
        raise UnreadablePicture()
    if turn != 1:
        block = _only_orientation(turn)
        parts.insert(1, struct.pack(">I", len(block)) + b"eXIf" + block
                     + struct.pack(">I", zlib.crc32(b"eXIf" + block)))
    return _PNG_HEAD + b"".join(parts)


# --- WebP ---------------------------------------------------------------------

_WEBP_IMAGE = {b"VP8 ", b"VP8L", b"ALPH"}
_WEBP_EXIF, _WEBP_XMP = 0x08, 0x04


def _webp_chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    out, at = [], 0
    while at < len(data):
        if at + 8 > len(data):
            raise UnreadablePicture()
        kind = data[at:at + 4]
        (size,) = struct.unpack_from("<I", data, at + 4)
        if at + 8 + size > len(data):
            raise UnreadablePicture()
        out.append((kind, data[at + 8:at + 8 + size]))
        at += 8 + size + (size & 1)
    return out


def _webp_chunk(kind: bytes, body: bytes) -> bytes:
    return kind + struct.pack("<I", len(body)) + body + (b"\x00" if len(body) & 1 else b"")


def _webp(data: bytes) -> bytes:
    (size,) = struct.unpack_from("<I", data, 4)
    if 8 + size > len(data):
        raise UnreadablePicture()
    chunks = _webp_chunks(data[12:8 + size])
    turn = next((_orientation(b) for k, b in chunks if k == b"EXIF"), 1)
    extended = any(k == b"VP8X" for k, _ in chunks)
    parts, drawn = [], False
    for kind, body in chunks:
        if kind == b"VP8X" and len(body) >= 10:
            flags = body[0] & ~(_WEBP_EXIF | _WEBP_XMP)
            body = bytes([flags | (_WEBP_EXIF if turn != 1 else 0)]) + body[1:10]
        elif kind == b"ANMF" and len(body) >= 16:
            body = body[:16] + b"".join(
                _webp_chunk(k, b) for k, b in _webp_chunks(body[16:]) if k in _WEBP_IMAGE)
            drawn = True
        elif kind in _WEBP_IMAGE:
            drawn = drawn or kind != b"ALPH"
        elif kind not in (b"ICCP", b"ANIM"):
            continue
        parts.append(_webp_chunk(kind, body))
    if not drawn:
        raise UnreadablePicture()
    if turn != 1 and extended:
        parts.append(_webp_chunk(b"EXIF", _only_orientation(turn)))
    body = b"WEBP" + b"".join(parts)
    return b"RIFF" + struct.pack("<I", len(body)) + body


# --- GIF ----------------------------------------------------------------------

_GIF_LOOPS = (b"NETSCAPE2.0", b"ANIMEXTS1.0")


def _gif(data: bytes) -> bytes:
    def blocks_end(at: int) -> int:
        while data[at]:
            at += 1 + data[at]
        return at + 1

    def table(flags: int) -> int:
        return 3 * (2 << (flags & 7)) if flags & 0x80 else 0

    try:
        at = 13 + table(data[10])
        parts, drawn = [data[:at]], False
        while data[at] != 0x3B:
            start = at
            if data[at] == 0x2C:
                at = blocks_end(at + 11 + table(data[at + 9]))
                keep = drawn = True
            elif data[at] == 0x21:
                label = data[at + 1]
                keep = label == 0xF9 or (label == 0xFF and data[at + 3:at + 14] in _GIF_LOOPS)
                at = blocks_end(at + 2)
            else:
                raise UnreadablePicture()
            if at > len(data):
                raise UnreadablePicture()
            if keep:
                parts.append(data[start:at])
    except IndexError as exc:
        raise UnreadablePicture() from exc
    if not drawn:
        raise UnreadablePicture()
    return b"".join(parts) + b"\x3b"


# --- what the applications call -------------------------------------------------


def clean(data: bytes) -> tuple[bytes, str]:
    """The picture without its hidden details, and the type its own bytes say
    it is. Raises :class:`UnreadablePicture`."""
    if data.startswith(b"\xff\xd8\xff"):
        return _jpeg(data), "image/jpeg"
    if data.startswith(_PNG_HEAD):
        return _png(data), "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return _webp(data), "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return _gif(data), "image/gif"
    raise UnreadablePicture()


def clean_base64(data_base64: str) -> str:
    """:func:`clean` for an upload, which arrives as base64."""
    try:
        data = base64.b64decode(data_base64)
    except (binascii.Error, ValueError) as exc:
        raise UnreadablePicture() from exc
    return base64.b64encode(clean(data)[0]).decode("ascii")


def for_serving(picture: tuple[bytes, str], attachment_id: str) -> Optional[tuple[bytes, str]]:
    """A stored picture, cleaned; None when it cannot be read, which every
    caller answers as "no photo" rather than send the file as it is."""
    try:
        return clean(picture[0])
    except UnreadablePicture:
        log.warning("picture Attachment/%s (%s) not served: it could not be read, so its "
                    "hidden details could not be taken out", attachment_id, picture[1])
        return None


async def download(client: Any, attachment_id: str) -> Optional[tuple[bytes, str]]:
    """Read a stored picture from the CRM and clean it (:func:`for_serving`)."""
    return for_serving(await client.download_attachment(attachment_id), attachment_id)
