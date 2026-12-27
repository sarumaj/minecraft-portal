"""Resumable uploads: a pack's or a world's file sent in chunks by portal.js, so a page left, reloaded
or discarded during an upload loses nothing but the chunk under way, and the upload goes on from
where it stopped once the file is chosen again.

The server keeps only the partial file, in the server's folder of the writer (packs or imports),
hidden and named for its id and size: .resume-<32 hex>-<size>[.mrpack] (.mrpack in the packs
folder, whose tidy-up keeps hidden .mrpack files alone). Everything else about the upload is in its
ticket, which the writer signs (HMAC with the form secret) and the browser keeps: the upload's id,
the person, the server and its instance, the writer, the file's name and size, the SHA-256 of its
first HEAD_BYTES (to know the same file again, and checked on the disk at the end), what an import
brings, and when it began. A ticket is the person's alone (checked against who asks), its
server's and writer's alone, and good for TICKET_SECONDS; a partial file not written to for
IDLE_SECONDS is removed.

The steps, all POSTs to the writer's upload address with its query (server, instance, step):

    start   JSON {token, name, size, head[, parts, player]} -> {ticket, offset: 0, chunk}
    status  X-Upload-Ticket -> {offset, tail}: the bytes on the disk, and the SHA-256 of the last
            (at most TAIL_BYTES) of them, so the browser checks that a file chosen again is the same
    chunk   X-Upload-Ticket, X-Upload-Offset, X-Chunk-Sha256, the bytes -> {offset}; written only
            at the offset the disk has, and kept only when their SHA-256 is the one sent
    finish  X-Upload-Ticket -> {next}: the whole file checked and placed as an upload in one body is
    abort   X-Upload-Ticket -> {next}: the partial file removed
"""

from __future__ import annotations

import base64
import contextlib
import dataclasses
import fcntl
import hashlib
import hmac
import json
import os
import re
import secrets
from collections.abc import Callable, Generator
from pathlib import Path
from typing import Any, BinaryIO, cast

# A chunk at most (portal.js sends CHUNK_BYTES), the bytes a ticket's head covers, the bytes a
# status's tail covers.
CHUNK_BYTES = 8 << 20
HEAD_BYTES = 1 << 20
TAIL_BYTES = 1 << 20
TICKET_SECONDS = 86_400
IDLE_SECONDS = 86_400
# Partial uploads of one server's writer folder at once (each may hold up to the size limit).
OPEN_MAX = 3
# What a status reports as written just now (the header's list: uploading, else paused).
ACTIVE_SECONDS = 30
TICKET_MAX = 2048
HEX64 = re.compile(r"^[0-9a-f]{64}$")
TICKET = re.compile(r"^[A-Za-z0-9_-]{1,2000}\.[A-Za-z0-9_-]{43}$")
UPLOAD_ID = re.compile(r"^[0-9a-f]{32}$")
PARTIAL = re.compile(r"^\.resume-([0-9a-f]{32})-([1-9][0-9]{0,14})(\.mrpack)?$")
READ = 1 << 16


class ResumeRefused(Exception):
    """A step turned down; the message is a message key (ui.MESSAGES)."""


class ResumeExpired(ResumeRefused):
    """A ticket too old (resume_expired): its partial file goes too."""

    def __init__(self, ticket: Ticket) -> None:
        super().__init__("resume_expired")
        self.ticket = ticket


class ResumeOffset(Exception):
    """A chunk not at the partial file's end, or one that did not arrive whole and right, or a
    finish before the whole file: the offset the file has (the browser goes on from there)."""

    def __init__(self, offset: int) -> None:
        super().__init__(offset)
        self.offset = offset


@dataclasses.dataclass(frozen=True)
class Ticket:  # pylint: disable=too-many-instance-attributes  # the upload's fields, one each
    """What the writer signed about an upload (module docstring)."""

    id: str
    user: str
    server: str
    instance: str
    writer: str
    name: str
    size: int
    head: str
    created: float
    parts: tuple[str, ...] = ()
    player: str = ""

    def as_json(self) -> dict[str, Any]:
        """Its fields as the ticket carries them."""
        return dataclasses.asdict(self) | {"parts": list(self.parts)}


@dataclasses.dataclass(frozen=True)
class Partial:
    """A partial upload in a folder: its id, its whole size, the bytes it has and when it was last
    written."""

    id: str
    size: int
    offset: int
    mtime: float

    @property
    def percent(self) -> int:
        """How far it is."""
        return self.offset * 100 // self.size


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _mac(secret: bytes, payload: str) -> str:
    return _b64(hmac.new(secret, b"resume\0" + payload.encode("ascii"), hashlib.sha256).digest())


def sign(secret: bytes, ticket: Ticket) -> str:
    """The ticket as the browser keeps it: its fields (base64url JSON, readable: the browser compares
    the name, size and head of a file chosen again) and their signature."""
    payload = _b64(json.dumps(ticket.as_json(), separators=(",", ":"), sort_keys=True).encode())
    return f"{payload}.{_mac(secret, payload)}"


def verify(secret: bytes, text: str, scope: tuple[str, str, str, str], now: float) -> Ticket:
    """The ticket's fields when it is one this portal signed for scope (the person, the server,
    its instance and the writer) and not older than TICKET_SECONDS; ResumeRefused("resume_ticket")
    otherwise ("resume_expired" for one too old)."""
    if len(text) > TICKET_MAX or not TICKET.fullmatch(text):
        raise ResumeRefused("resume_ticket")
    payload, _, mac = text.partition(".")
    if not hmac.compare_digest(mac, _mac(secret, payload)):
        raise ResumeRefused("resume_ticket")
    try:
        data: Any = json.loads(_unb64(payload))
    except ValueError as error:
        raise ResumeRefused("resume_ticket") from error
    ticket = from_fields(cast(dict[str, Any], data) if isinstance(data, dict) else {})
    if ticket is None or (ticket.user, ticket.server, ticket.instance, ticket.writer) != scope:
        raise ResumeRefused("resume_ticket")
    if not 0 <= now - ticket.created <= TICKET_SECONDS:
        raise ResumeExpired(ticket)
    return ticket


def from_fields(fields: dict[str, Any]) -> Ticket | None:
    """A ticket of the fields a signed ticket carries, each of its type; None otherwise (a ticket
    signed by an older portal)."""
    texts = ("id", "user", "server", "instance", "writer", "name", "head", "player")
    if not all(isinstance(fields.get(key), str) for key in texts):
        return None
    size, created, parts = fields.get("size"), fields.get("created"), fields.get("parts")
    if not (isinstance(size, int) and not isinstance(size, bool) and size > 0):
        return None
    if not (isinstance(created, (int, float)) and not isinstance(created, bool)):
        return None
    if not (isinstance(parts, list) and all(isinstance(part, str) for part in cast(list[Any], parts))):
        return None
    if not (UPLOAD_ID.fullmatch(fields["id"]) and HEX64.fullmatch(fields["head"])):
        return None
    return Ticket(
        id=fields["id"],
        user=fields["user"],
        server=fields["server"],
        instance=fields["instance"],
        writer=fields["writer"],
        name=fields["name"],
        size=size,
        head=fields["head"],
        created=float(created),
        parts=tuple(cast(list[str], parts)),
        player=fields["player"],
    )


def partial_name(upload_id: str, size: int, suffix: str) -> str:
    """A partial upload's file name in its folder."""
    return f".resume-{upload_id}-{size}{suffix}"


def list_partials(folder: Path) -> list[Partial]:
    """The partial uploads in a folder (regular files of PARTIAL's names, never through a link)."""
    found: list[Partial] = []
    with contextlib.suppress(OSError), os.scandir(folder) as entries:
        for entry in entries:
            match = PARTIAL.fullmatch(entry.name)
            if match and entry.is_file(follow_symlinks=False):
                info = entry.stat(follow_symlinks=False)
                found.append(Partial(match.group(1), int(match.group(2)), info.st_size, info.st_mtime))
    return found


def reserved(folder: Path) -> int:
    """The bytes the folder's partial uploads still need."""
    return sum(max(0, item.size - item.offset) for item in list_partials(folder))


def remove_stale(folder: Path, now: float, suffix: str) -> None:
    """Removes the partial uploads not written to for IDLE_SECONDS."""
    for item in list_partials(folder):
        if now - item.mtime > IDLE_SECONDS:
            path = folder / partial_name(item.id, item.size, suffix)
            # One a step holds (busy) or that went meanwhile stays as it is.
            with contextlib.suppress(OSError, ResumeRefused), locked_path(path):
                path.unlink()


def path_of(folder: Path, ticket: Ticket, suffix: str) -> Path:
    """The ticket's partial file's path."""
    return folder / partial_name(ticket.id, ticket.size, suffix)


def create(folder: Path, ticket: Ticket, suffix: str) -> None:
    """The ticket's partial file, new and empty (never over another file or through a link)."""
    path = folder / partial_name(ticket.id, ticket.size, suffix)
    os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o640))


@contextlib.contextmanager
def opened(folder: Path, ticket: Ticket, suffix: str) -> Generator[BinaryIO]:
    """The ticket's partial file, open to read and write (unbuffered: what was written is on the
    file) and locked, one step of an upload at a time, the lock held on the file its name still
    names; ResumeRefused("resume_gone") when it is no longer there, ("resume_busy") while another
    step holds it."""
    with locked_path(folder / partial_name(ticket.id, ticket.size, suffix)) as file:
        yield file


@contextlib.contextmanager
def locked_path(path: Path) -> Generator[BinaryIO]:
    """A partial file open and locked (opened's), by its path."""
    try:
        handle = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError as error:
        raise ResumeRefused("resume_gone") from error
    file = cast(BinaryIO, os.fdopen(handle, "r+b", buffering=0))
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ResumeRefused("resume_busy") from error
        # Removed (or replaced) while this waited for it: not this upload's file any more.
        try:
            same = os.stat(path, follow_symlinks=False).st_ino == os.fstat(handle).st_ino
        except OSError:
            same = False
        if not same:
            raise ResumeRefused("resume_gone")
        yield file
    finally:
        file.close()


def remove(folder: Path, ticket: Ticket, suffix: str) -> None:
    """Removes the ticket's partial file under its lock (never under a step that writes it:
    ResumeRefused("resume_busy") then; nothing when it is gone)."""
    path = folder / partial_name(ticket.id, ticket.size, suffix)
    with contextlib.suppress(FileNotFoundError):
        try:
            with locked_path(path):
                path.unlink()
        except ResumeRefused as refusal:
            if str(refusal) != "resume_gone":
                raise


def digest_range(file: BinaryIO, start: int, end: int) -> str:
    """The SHA-256 of the file's bytes from start to end."""
    hasher = hashlib.sha256()
    file.seek(start)
    left = end - start
    while left > 0:
        data = file.read(min(READ, left))
        if not data:
            break
        hasher.update(data)
        left -= len(data)
    return hasher.hexdigest()


def offset_of(file: BinaryIO) -> int:
    """The bytes the partial file has."""
    return os.fstat(file.fileno()).st_size


def tail_of(file: BinaryIO) -> str:
    """The SHA-256 of the partial file's last TAIL_BYTES (or fewer: all it has)."""
    end = offset_of(file)
    return digest_range(file, max(0, end - TAIL_BYTES), end)


def append(file: BinaryIO, length: int, expected: str, read: Callable[[int], bytes]) -> int:
    """Writes the chunk of length bytes that read gives at the partial file's end (opened's file:
    unbuffered), keeping it only when its SHA-256 is expected (else cut back:
    ResumeRefused("resume_chunk")); the new offset. A read or a write that fails (its exception
    propagates) leaves the file as it was too."""
    start = offset_of(file)
    hasher = hashlib.sha256()
    file.seek(start)
    kept = False
    try:
        left = length
        while left > 0:
            data = read(min(READ, left))
            if not data:
                raise ResumeRefused("resume_chunk")
            hasher.update(data)
            view = memoryview(data)
            while view:
                view = view[file.write(view) or 0 :]
            left -= len(data)
        if not hmac.compare_digest(hasher.hexdigest(), expected):
            raise ResumeRefused("resume_chunk")
        os.fsync(file.fileno())
        kept = True
    finally:
        if not kept:
            os.ftruncate(file.fileno(), start)
    return start + length


def new_id() -> str:
    """A new upload's id (128 random bits)."""
    return secrets.token_hex(16)
