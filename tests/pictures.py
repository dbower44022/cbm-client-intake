"""Small real pictures for tests, and the same ones as a phone would write
them: turned on their side, with the camera and the GPS position inside."""

from __future__ import annotations

import base64
import struct
import zlib

CAMERA = b"Secret Phone 9\x00"
LATITUDE = struct.pack(">6I", 41, 1, 29, 1, 5999, 100)   # 41 deg 29' 59.99"
XMP = b"<x:xmpmeta><exif:GPSLatitude>41,29.99N</exif:GPSLatitude></x:xmpmeta>"
SECRETS = (CAMERA, LATITUDE, b"GPSLatitude", b"SECRET")


def phone_tiff(turn: int = 6) -> bytes:
    """A big-endian EXIF block: camera model, orientation, and a GPS block."""
    ifd0 = 8
    gps = ifd0 + 2 + 3 * 12 + 4
    texts = gps + 2 + 2 * 12 + 4
    out = b"MM\x00*" + struct.pack(">I", ifd0)
    out += struct.pack(">H", 3)
    out += struct.pack(">HHII", 0x0110, 2, len(CAMERA), texts)
    out += struct.pack(">HHIHH", 0x0112, 3, 1, turn, 0)
    out += struct.pack(">HHII", 0x8825, 4, 1, gps) + struct.pack(">I", 0)
    out += struct.pack(">H", 2)
    out += struct.pack(">HHI", 0x0001, 2, 2) + b"N\x00\x00\x00"
    out += struct.pack(">HHII", 0x0002, 5, 3, texts + len(CAMERA)) + struct.pack(">I", 0)
    return out + CAMERA + LATITUDE


def _segment(marker: int, body: bytes) -> bytes:
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(body) + 2) + body


# An 8 x 16 grey JPEG, two blocks tall: every value is mid grey, so the scan is
# two DC "no change" codes and two end-of-block codes.
_JFIF = _segment(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
_JPEG_BODY = (
    _segment(0xDB, b"\x00" + b"\x10" * 64)
    + _segment(0xC0, struct.pack(">BHHB", 8, 16, 8, 1) + b"\x01\x11\x00")
    + _segment(0xC4, b"\x00" + b"\x01" + b"\x00" * 15 + b"\x00")
    + _segment(0xC4, b"\x10" + b"\x01" + b"\x00" * 15 + b"\x00")
    + _segment(0xDA, b"\x01\x01\x00\x00\x3f\x00") + b"\x0f")

JPEG = b"\xff\xd8" + _JFIF + _JPEG_BODY + b"\xff\xd9"


def phone_jpeg(turn: int = 6) -> bytes:
    return (b"\xff\xd8" + _segment(0xE1, b"Exif\x00\x00" + phone_tiff(turn)) + _JFIF
            + _segment(0xE1, b"http://ns.adobe.com/xap/1.0/\x00" + XMP)
            + _segment(0xED, b"Photoshop 3.0\x00SECRET") + _segment(0xFE, b"SECRET")
            + _segment(0xE2, b"MPF\x00SECRET")
            + _JPEG_BODY + b"\xff\xd9"
            + b"\xff\xd8" + _segment(0xE1, b"Exif\x00\x00" + phone_tiff()) + b"SECRET video")


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


_PNG_HEAD = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 2, 8, 0, 0, 0, 0))
_PNG_BODY = _chunk(b"IDAT", zlib.compress(b"\x00\x80\x00\x80"))
PNG = _PNG_HEAD + _PNG_BODY + _chunk(b"IEND", b"")


def phone_png(turn: int = 6) -> bytes:
    return (_PNG_HEAD + _chunk(b"tEXt", b"Comment\x00SECRET")
            + _chunk(b"iTXt", b"XML:com.adobe.xmp\x00\x00\x00\x00\x00" + XMP) + _PNG_BODY
            + _chunk(b"eXIf", phone_tiff(turn)) + _chunk(b"IEND", b"") + b"SECRET")


# A 1 x 1 lossless WebP.
_VP8L = base64.b64decode("UklGRhoAAABXRUJQVlA4TA0AAAAvAAAAEAcQERGIiP4HAA==")[20:33]


def _riff(*chunks: tuple[bytes, bytes]) -> bytes:
    body = b"WEBP" + b"".join(
        k + struct.pack("<I", len(b)) + b + b"\x00" * (len(b) & 1) for k, b in chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


WEBP = _riff((b"VP8L", _VP8L))


def phone_webp(turn: int = 6) -> bytes:
    return _riff((b"VP8X", b"\x0c" + b"\x00" * 9), (b"VP8L", _VP8L),
                 (b"EXIF", phone_tiff(turn)), (b"XMP ", XMP), (b"ODD ", b"SECRET")) + b"SECRET"


_GIF_HEAD = b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff"
_GIF_LOOP = b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"
_GIF_BODY = b"\x21\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00"
GIF = _GIF_HEAD + _GIF_LOOP + _GIF_BODY + b"\x3b"
PHONE_GIF = (_GIF_HEAD + _GIF_LOOP + b"\x21\xfe\x06SECRET\x00"
             + b"\x21\xff\x0bXMP DataXMP" + bytes([len(XMP)]) + XMP + b"\x00"
             + _GIF_BODY + b"\x3bSECRET")


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")
