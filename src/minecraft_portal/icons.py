"""A server's icon, as the Minecraft client shows it in its server list: an upload checked
strictly and drawn again here, so what the host copies into the server (server-icon.png) is a PNG
this module wrote itself, never the uploaded bytes.

An upload is taken when it is a PNG of exactly ICON_SIZE × ICON_SIZE pixels, not interlaced, of a
colour type and bit depth the PNG standard allows, whose chunks are whole (their CRCs right) and
whose image data inflates to exactly the size its rows need (nothing more: no bomb). Its pixels
are then encoded anew as 8-bit RGBA with no other chunk: no text, no profile, no trailing bytes
of another format riding along.
"""

from __future__ import annotations

import struct
import zlib

ICON_SIZE = 64
# An upload at most (a 64 × 64 image needs a few KB; a camera's metadata would not fit, nor matter).
UPLOAD_MAX = 256 * 1024
SIGNATURE = b"\x89PNG\r\n\x1a\n"
# The colour types and the bit depths each allows (PNG 1.2, 11.2.2), and their channels.
DEPTHS = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


class IconRefused(Exception):
    """An upload that is no icon this module takes; the message is a message key (ui.MESSAGES):
    icon_invalid (no PNG, broken, interlaced) or icon_size (not ICON_SIZE square)."""


def chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    """The PNG's chunks (type, data) up to IEND, each with its CRC checked; IconRefused for
    anything else (no signature, a chunk cut short, bytes after IEND)."""
    if not data.startswith(SIGNATURE):
        raise IconRefused("icon_invalid")
    found: list[tuple[bytes, bytes]] = []
    at = len(SIGNATURE)
    while True:
        if at + 12 > len(data):
            raise IconRefused("icon_invalid")
        length, kind = struct.unpack(">I4s", data[at : at + 8])
        end = at + 8 + length
        if end + 4 > len(data) or not kind.isalpha():
            raise IconRefused("icon_invalid")
        body = data[at + 8 : end]
        if zlib.crc32(kind + body) != struct.unpack(">I", data[end : end + 4])[0]:
            raise IconRefused("icon_invalid")
        found.append((kind, body))
        at = end + 4
        if kind == b"IEND":
            if at != len(data):
                raise IconRefused("icon_invalid")
            return found


def paeth(left: int, up: int, corner: int) -> int:
    """The PNG Paeth predictor."""
    estimate = left + up - corner
    to_left, to_up, to_corner = abs(estimate - left), abs(estimate - up), abs(estimate - corner)
    if to_left <= to_up and to_left <= to_corner:
        return left
    return up if to_up <= to_corner else corner


def unfilter(raw: bytes, row_bytes: int, step: int) -> list[bytes]:
    """The image's rows with their filters undone (raw: each row's filter byte, then its bytes;
    step: the bytes of a pixel, at least 1); IconRefused for an unknown filter."""
    rows: list[bytes] = []
    previous = bytearray(row_bytes)
    for start in range(0, len(raw), row_bytes + 1):
        kind, line = raw[start], bytearray(raw[start + 1 : start + 1 + row_bytes])
        if kind > 4:
            raise IconRefused("icon_invalid")
        for index in range(row_bytes):
            left = line[index - step] if index >= step else 0
            up = previous[index]
            corner = previous[index - step] if index >= step else 0
            predicted = (0, left, up, (left + up) // 2, paeth(left, up, corner))[kind]
            line[index] = (line[index] + predicted) & 0xFF
        rows.append(bytes(line))
        previous = line
    return rows


def samples(row: bytes, depth: int, count: int) -> list[int]:
    """A row's samples as numbers (depth bits each, 16-bit ones whole)."""
    if depth == 16:
        return [int.from_bytes(row[index : index + 2]) for index in range(0, 2 * count, 2)]
    if depth == 8:
        return list(row[:count])
    per_byte, mask = 8 // depth, (1 << depth) - 1
    return [(row[index // per_byte] >> (8 - depth * (index % per_byte + 1))) & mask for index in range(count)]


def rgba(  # pylint: disable=too-many-arguments,too-many-positional-arguments,too-many-locals  # the image's parts
    rows: list[bytes], color: int, depth: int, palette: bytes, alpha: bytes, size: int
) -> bytes:
    """The pixels as 8-bit RGBA, row after row (a palette's entries and its tRNS alphas; a grey
    or RGB image's tRNS key colour transparent)."""
    channels = CHANNELS[color]
    scale = 255 / ((1 << depth) - 1) if depth < 8 else 1
    out = bytearray()
    key = [int.from_bytes(alpha[index : index + 2]) for index in range(0, len(alpha), 2)] if color in (0, 2) else []
    for row in rows:
        values = samples(row, depth, size * channels)
        for index in range(size):
            pixel = values[index * channels : (index + 1) * channels]
            if color == 3:
                entry = pixel[0]
                if 3 * entry + 3 > len(palette):
                    raise IconRefused("icon_invalid")
                out += palette[3 * entry : 3 * entry + 3] + bytes([alpha[entry] if entry < len(alpha) else 255])
                continue
            opaque = 0 if key and pixel == key[: len(pixel)] else 255
            narrow = [value >> 8 if depth == 16 else round(value * scale) for value in pixel]
            if color == 0:
                out += bytes([narrow[0]] * 3 + [opaque])
            elif color == 2:
                out += bytes([*narrow, opaque])
            elif color == 4:
                out += bytes([narrow[0]] * 3 + [narrow[1]])
            else:
                out += bytes(narrow)
    return bytes(out)


def structure(found: list[tuple[bytes, bytes]], color: int, depth: int) -> tuple[bytes, bytes]:
    """The PNG's palette and transparency once its chunks are in the order and of the sizes PNG
    says (IHDR first and once; PLTE at most once, before the image data, of whole entries, as many
    as the depth may index; tRNS at most once, after PLTE and before the image data, of the colour
    type's size; IDAT in one run; no other critical chunk); IconRefused otherwise."""
    kinds = [kind for kind, _ in found]
    if b"IDAT" not in kinds:
        raise IconRefused("icon_invalid")
    first, last = kinds.index(b"IDAT"), len(kinds) - 1 - kinds[::-1].index(b"IDAT")
    if any(kind != b"IDAT" for kind in kinds[first : last + 1]):
        raise IconRefused("icon_invalid")
    if any(kind[0:1].isupper() and kind not in (b"IHDR", b"PLTE", b"IDAT", b"IEND") for kind in kinds):
        raise IconRefused("icon_invalid")
    for name in (b"IHDR", b"PLTE", b"tRNS", b"IEND"):
        if kinds.count(name) > 1:
            raise IconRefused("icon_invalid")
    bodies = dict(found)
    palette, alpha = bodies.get(b"PLTE", b""), bodies.get(b"tRNS", b"")
    if b"PLTE" in bodies and (
        color in (0, 4) or not palette or len(palette) % 3 or len(palette) // 3 > min(256, 1 << depth)
    ):
        raise IconRefused("icon_invalid")
    if color == 3 and b"PLTE" not in bodies:
        raise IconRefused("icon_invalid")
    if b"PLTE" in bodies and kinds.index(b"PLTE") > first:
        raise IconRefused("icon_invalid")
    if b"tRNS" in bodies:
        sizes = {0: (2,), 2: (6,), 3: tuple(range(1, len(palette) // 3 + 1))}
        position = kinds.index(b"tRNS")
        if len(alpha) not in sizes.get(color, ()) or position > first:
            raise IconRefused("icon_invalid")
        if b"PLTE" in bodies and position < kinds.index(b"PLTE"):
            raise IconRefused("icon_invalid")
    return palette, alpha


def decode(data: bytes) -> bytes:  # pylint: disable=too-many-locals  # the header's fields
    """The upload's pixels as 8-bit RGBA (ICON_SIZE rows of ICON_SIZE); IconRefused for anything
    that is not as the module says."""
    if len(data) > UPLOAD_MAX:
        raise IconRefused("icon_invalid")
    found = chunks(data)
    if not found or found[0][0] != b"IHDR" or len(found[0][1]) != 13:
        raise IconRefused("icon_invalid")
    width, height, depth, color, compression, method, interlace = struct.unpack(">IIBBBBB", found[0][1])
    if depth not in DEPTHS.get(color, ()) or compression or method or interlace:
        raise IconRefused("icon_invalid")
    if (width, height) != (ICON_SIZE, ICON_SIZE):
        raise IconRefused("icon_size")
    palette, alpha = structure(found, color, depth)
    bits = CHANNELS[color] * depth
    row_bytes = (width * bits + 7) // 8
    expected = height * (row_bytes + 1)
    inflate = zlib.decompressobj()
    try:
        raw = inflate.decompress(b"".join(body for kind, body in found if kind == b"IDAT"), expected + 1)
    except zlib.error as error:
        raise IconRefused("icon_invalid") from error
    if len(raw) != expected or not inflate.eof or inflate.unconsumed_tail or inflate.unused_data:
        raise IconRefused("icon_invalid")
    return rgba(unfilter(raw, row_bytes, max(1, bits // 8)), color, depth, palette, alpha, width)


def chunk(kind: bytes, body: bytes) -> bytes:
    """A PNG chunk: its length, type, data and CRC."""
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def encode(pixels: bytes, size: int = ICON_SIZE) -> bytes:
    """8-bit RGBA pixels (size rows of size) as a PNG of IHDR, IDAT and IEND alone."""
    stride = 4 * size
    raw = b"".join(b"\x00" + pixels[start : start + stride] for start in range(0, len(pixels), stride))
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def clean(data: bytes) -> bytes:
    """The icon to keep for an upload: its pixels encoded anew (encode); IconRefused as decode."""
    return encode(decode(data))
