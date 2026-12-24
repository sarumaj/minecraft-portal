"""A streaming reader of multipart/form-data (RFC 7578), as a browser sends a form with a file:
the parts one after the other, each part's data in chunks, so a large file never sits in
memory. Strict: no preamble, at most MAX_PARTS parts, headers of at most HEADERS_MAX bytes."""

from __future__ import annotations

import email.parser
import email.policy
import re
from collections.abc import Callable, Iterator

# A boundary as RFC 2046 allows it (1 to 70 characters of its set, a space not last).
BOUNDARY = re.compile(r"^[0-9A-Za-z'()+_,./:=? -]{0,69}[0-9A-Za-z'()+_,./:=?-]$")
HEADERS_MAX = 8192
MAX_PARTS = 8
CHUNK = 1 << 16


class MultipartError(Exception):
    """A body that is not well-formed multipart/form-data."""


def boundary_of(content_type: str) -> str | None:
    """The boundary of a multipart/form-data Content-Type, None for another type."""
    message = email.parser.HeaderParser(policy=email.policy.HTTP).parsestr(f"Content-Type: {content_type}\n\n")
    if message.get_content_type() != "multipart/form-data":
        return None
    boundary = message.get_param("boundary")
    if not isinstance(boundary, str) or not BOUNDARY.fullmatch(boundary):
        return None
    return boundary


class Part:
    """One part: its form field's name, its file name (None for a plain field)."""

    def __init__(self, reader: MultipartReader, name: str, filename: str | None) -> None:
        self.reader = reader
        self.name = name
        self.filename = filename

    def chunks(self) -> Iterator[bytes]:
        """The part's data, chunk by chunk (each part's before the next part's)."""
        return self.reader.data()

    def read(self, limit: int) -> bytes:
        """The part's whole data; MultipartError beyond limit bytes."""
        data = b""
        for chunk in self.chunks():
            data += chunk
            if len(data) > limit:
                raise MultipartError("a field is too long")
        return data


class MultipartReader:
    """Reads the parts from read(n), which returns up to n bytes (b"" at the end)."""

    def __init__(self, read: Callable[[int], bytes], boundary: str) -> None:
        self.read = read
        self.delimiter = b"\r\n--" + boundary.encode("ascii")
        self.buffer = b""
        self.done = False
        self.in_data = False

    def fill(self, wanted: int) -> bool:
        """Reads until the buffer holds wanted bytes; False at the body's end before that."""
        while len(self.buffer) < wanted:
            chunk = self.read(CHUNK)
            if not chunk:
                return False
            self.buffer += chunk
        return True

    def parts(self) -> Iterator[Part]:
        """The parts in order; each one's data must be read (or left) before the next."""
        # The body starts with the first delimiter (without its CRLF): no preamble.
        first = self.delimiter[2:] + b"\r\n"
        if not self.fill(len(first)) or not self.buffer.startswith(first):
            raise MultipartError("the body does not start with the boundary")
        self.buffer = self.buffer[len(first) :]
        count = 0
        while not self.done:
            count += 1
            if count > MAX_PARTS:
                raise MultipartError("too many parts")
            name, filename = self.headers()
            self.in_data = True
            yield Part(self, name, filename)
            # Whatever the caller left of the part's data.
            for _ in self.data():
                pass

    def headers(self) -> tuple[str, str | None]:
        """A part's headers: the field's name and file name (Content-Disposition)."""
        while b"\r\n\r\n" not in self.buffer:
            # Room for a separator that arrives in pieces; the headers' own size is checked below.
            if len(self.buffer) > HEADERS_MAX + 3:
                raise MultipartError("a part's headers are too long")
            chunk = self.read(CHUNK)
            if not chunk:
                raise MultipartError("the body ends in a part's headers")
            self.buffer += chunk
        raw, _, self.buffer = self.buffer.partition(b"\r\n\r\n")
        if len(raw) > HEADERS_MAX:
            raise MultipartError("a part's headers are too long")
        message = email.parser.BytesHeaderParser(policy=email.policy.HTTP).parsebytes(raw + b"\r\n\r\n")
        if message.get_content_disposition() != "form-data":
            raise MultipartError("a part is no form field")
        name = message.get_param("name", header="content-disposition")
        filename = message.get_param("filename", header="content-disposition")
        if not isinstance(name, str):
            raise MultipartError("a part has no field name")
        return name, filename if isinstance(filename, str) else None

    def data(self) -> Iterator[bytes]:
        """The current part's data up to the next delimiter."""
        while self.in_data:
            found = self.buffer.find(self.delimiter)
            if found >= 0:
                chunk, self.buffer = self.buffer[:found], self.buffer[found + len(self.delimiter) :]
                self.in_data = False
                self.after_delimiter()
                if chunk:
                    yield chunk
                return
            # Keep what could be the start of the delimiter.
            keep = len(self.delimiter) - 1
            if len(self.buffer) > keep:
                chunk, self.buffer = self.buffer[:-keep], self.buffer[-keep:]
                yield chunk
            more = self.read(CHUNK)
            if not more:
                raise MultipartError("the body ends in a part")
            self.buffer += more

    def after_delimiter(self) -> None:
        """After a delimiter: CRLF and the next part, or "--" and the end."""
        if not self.fill(2):
            raise MultipartError("the body ends after a boundary")
        if self.buffer.startswith(b"--"):
            self.done = True
            self.buffer = b""
        elif self.buffer.startswith(b"\r\n"):
            self.buffer = self.buffer[2:]
        else:
            raise MultipartError("a boundary is followed by something else")
