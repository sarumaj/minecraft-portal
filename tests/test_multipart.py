"""The streaming multipart/form-data reader: parts as browsers send them, read in any piece
sizes, and the bodies it refuses."""

# The test names say what each test checks.
# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import os

import pytest
from conftest import multipart

from minecraft_portal.multipart import MultipartError, MultipartReader, boundary_of


def parts(
    body: bytes, piece: int, boundary: str = "----WebKitFormBoundaryX3abcDEF"
) -> list[tuple[str, str | None, bytes]]:
    stream = io.BytesIO(body)
    reader = MultipartReader(lambda n: stream.read(min(n, piece)), boundary)
    return [(part.name, part.filename, b"".join(part.chunks())) for part in reader.parts()]


@pytest.mark.parametrize("piece", [1, 2, 7, 41, 1000, 1 << 20])
def test_the_parts_whatever_the_pieces(piece: int) -> None:
    data = os.urandom(3000) + b"\r\n--" + b"\r\n------WebKitFormBoundaryX3ab"
    body, _ = multipart([("token", None, b"abc"), ("empty", None, b"")], [("file", "a b.mrpack", data)])
    assert parts(body, piece) == [("token", None, b"abc"), ("empty", None, b""), ("file", "a b.mrpack", data)]


def test_a_part_left_unread_is_skipped() -> None:
    body, _ = multipart([("a", None, b"1" * 500), ("b", None, b"2")])
    stream = io.BytesIO(body)
    reader = MultipartReader(stream.read, "----WebKitFormBoundaryX3abcDEF")
    seen = [part.name for part in reader.parts()]
    assert seen == ["a", "b"]


def test_a_field_too_long_is_refused() -> None:
    body, _ = multipart([("token", None, b"x" * 300)])
    stream = io.BytesIO(body)
    reader = MultipartReader(stream.read, "----WebKitFormBoundaryX3abcDEF")
    with pytest.raises(MultipartError):
        for part in reader.parts():
            part.read(256)


B = b"------WebKitFormBoundaryX3abcDEF"
FIELD = b'Content-Disposition: form-data; name="a"'


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"preamble\r\n------WebKitFormBoundaryX3abcDEF\r\n",
        b'------WebKitFormBoundaryX3abcDEF\r\nContent-Disposition: form-data; name="a"\r\n\r\nno end',
        b'------WebKitFormBoundaryX3abcDEF\r\nContent-Disposition: form-data; name="a"',
        B + b"\r\nContent-Disposition: attachment\r\n\r\nx\r\n" + B + b"--",
        B + b"\r\nContent-Disposition: form-data\r\n\r\nx\r\n" + B + b"--",
        B + b"\r\n" + FIELD + b"\r\n\r\nx\r\n" + B + b"zz",
        B + b"\r\n" + FIELD + b"\r\n\r\nx\r\n" + B,
        b"------WebKitFormBoundaryX3abcDEF\r\n" + b"X: " + b"y" * 9000 + b"\r\n\r\n",
    ],
)
def test_a_body_not_well_formed_is_refused(body: bytes) -> None:
    with pytest.raises(MultipartError):
        parts(body, 64)


def test_too_many_parts_are_refused() -> None:
    body, _ = multipart([(f"f{i}", None, b"x") for i in range(9)])
    with pytest.raises(MultipartError):
        parts(body, 1000)


@pytest.mark.parametrize(
    ("content_type", "boundary"),
    [
        ("multipart/form-data; boundary=----WebKitFormBoundaryX3abcDEF", "----WebKitFormBoundaryX3abcDEF"),
        ('Multipart/Form-Data; boundary="abc"', "abc"),
        ("multipart/form-data", None),
        ("multipart/mixed; boundary=abc", None),
        ("application/x-www-form-urlencoded", None),
        ("multipart/form-data; boundary=" + "a" * 71, None),
        ('multipart/form-data; boundary="a;b"', None),
        ("", None),
    ],
)
def test_the_boundary_of_a_content_type(content_type: str, boundary: str | None) -> None:
    assert boundary_of(content_type) == boundary


def test_headers_of_the_full_size_pass_whatever_the_pieces() -> None:
    header = b'Content-Disposition: form-data; name="a"\r\nX-Pad: ' + b"p" * 8000
    header = header[:8192]
    body = b"------WebKitFormBoundaryX3abcDEF\r\n" + header + b"\r\n\r\nv\r\n------WebKitFormBoundaryX3abcDEF--\r\n"
    for piece in (1, 3, 8192 + 35, 1 << 20):
        assert parts(body, piece)[0][2] == b"v"
