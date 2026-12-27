"""The world imports folder (IMPORTS_DIR), shared with the host's import job: the archives
the maintainers upload (a world folder or a server's backup as .zip or .tar.gz), each with a
small request beside it, and the maintainers' cancellations; and the host's status file
(IMPORT_STATUS_FILE, read only) with each import's state.

An import is <id>.zip or <id>.tar.gz (the archive), <id>.json (the request, written once the
archive is in place: the host takes an import only with both) and, when cancelled while it
waits, <id>.cancel (empty). The archive is never opened here beyond its first bytes (zip or
gzip): the host treats it as untrusted and checks it whole.
"""

from __future__ import annotations

import contextlib
import dataclasses
import datetime
import json
import os
import re
import secrets
from pathlib import Path
from typing import Any, BinaryIO, cast

from . import packs
from .packs import PackRefused, free_bytes
from .progress import Progress, read_progress
from .security import Unreadable, read_capped, read_object

# A singleplayer world's host player: whose Minecraft account their data (level.dat's) is, or none.
PLAYER = re.compile(r"^([A-Za-z0-9_]{3,16})?$")
# The instance of the server an import is for (the one creation it is).
INSTANCE = re.compile(r"^[0-9a-f]{32}$")
# An import's id: its UTC time and 8 random hex digits (sorts as it was made).
ID = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{8}$")
# An upload's name: letters, digits, space, ".", "_", "+", "-", "(", ")", starting with a letter
# or digit, no "..", ending in .zip, .tar.gz or .tgz (any case).
UPLOAD_NAME = re.compile(
    r"^(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,95}\.(zip|tar\.gz|tgz)$", re.IGNORECASE | re.ASCII
)
# The files an upload and a request are written to until they are whole (hidden: the host passes
# over them); removed after a day when left by a crash.
INCOMING = re.compile(r"^\.incoming-[0-9a-f]{16}(\.json)?$")
# An import's archive in place.
ARCHIVE = re.compile(r"^(\d{8}T\d{6}Z-[0-9a-f]{8})\.(zip|tar\.gz)$")
# What an archive starts with: a zip's local file header, a gzip member (deflate).
MAGIC = {b"PK\x03\x04": "zip", b"\x1f\x8b\x08": "tar.gz"}
SNIFF = 4
SUFFIXES = {"zip": ".zip", "tar.gz": ".tar.gz"}
# What a maintainer chooses to bring besides the map (region/, entities/, poi/, level.dat), which
# always comes: the players' data, the Nether and the End, the mods' data, the settings.
PARTS = ("players", "dimensions", "mods", "settings")
STATES = ("queued", "running", "done", "failed", "cancelled")
# Imports not finished (no state, queued or running) at most: each is a large file on the disk.
WAITING_MAX = 3
REQUEST_MAX = 4096
STATUS_MAX = 1_000_000
# The host's message and note keys the page knows (texts is_<key>, in_<key>); others are shown
# as a generic text.
MESSAGES = frozenset(
    {
        "waiting",
        "running",
        "done",
        "cancelled",
        "bad_request",
        "bad_archive",
        "unsafe_archive",
        "too_large",
        "no_world",
        "ambiguous_world",
        "too_new",
        "unknown_version",
        "no_space",
        "unhealthy",
        "rollback_failed",
        "error",
        "bedrock_world",
    }
)
NOTES = frozenset(
    {
        "offline_players",
        "no_players",
        "no_dimensions",
        "no_mods",
        "settings_applied",
        "no_settings",
        "gamerules_kept",
        "gamerules_partial",
        "not_started",
        "player_written",
        "player_pending",
        "player_unassigned",
    }
)


class ImportRefused(PackRefused):
    """An import's upload or cancellation turned down; the message is a message key."""


@dataclasses.dataclass(frozen=True)
class Import:  # pylint: disable=too-many-instance-attributes  # a request and its state, field by field
    """An import as the page lists it: the request and the host's state of it."""

    id: str
    name: str
    size: int
    parts: tuple[str, ...]
    by: str
    created: str
    state: str
    message: str
    notes: tuple[str, ...]
    cancel_asked: bool
    progress: Progress | None = None

    @property
    def cancellable(self) -> bool:
        """Whether a maintainer may still cancel it: it waits and nobody has yet."""
        return self.state == "queued" and not self.cancel_asked


def stamp(now: float) -> str:
    """A UTC time as the files keep it."""
    return datetime.datetime.fromtimestamp(now, datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_id(now: float) -> str:
    """A new import's id."""
    return datetime.datetime.fromtimestamp(now, datetime.UTC).strftime("%Y%m%dT%H%M%SZ-") + secrets.token_hex(4)


def kind_of(name: str) -> str:
    """The archive's kind by its name: "zip" or "tar.gz"."""
    return "zip" if name.lower().endswith(".zip") else "tar.gz"


def read_status(status_file: Path) -> dict[str, dict[str, Any]]:
    """The host's states by import id, each checked ({"state", "message", "notes", "progress"}:
    the progress only while it runs); {} while the
    file is missing or not as it should be (the imports then show as waiting)."""
    try:
        data: Any = json.loads(read_capped(status_file, STATUS_MAX) or b"{}")
    except Unreadable, ValueError, RecursionError:
        return {}
    found: Any = cast(dict[str, Any], data).get("imports") if isinstance(data, dict) else None
    if not isinstance(found, dict):
        return {}
    states: dict[str, dict[str, Any]] = {}
    for key, value in cast(dict[Any, Any], found).items():
        if not (isinstance(key, str) and ID.fullmatch(key) and isinstance(value, dict)):
            continue
        entry = cast(dict[str, Any], value)
        state = entry.get("state")
        if state not in STATES:
            continue
        message = entry.get("message")
        notes: Any = entry.get("notes", [])
        states[key] = {
            "state": state,
            "message": message if isinstance(message, str) and message in MESSAGES else "",
            "notes": tuple(
                note
                for note in cast(list[Any], notes if isinstance(notes, list) else [])
                if isinstance(note, str) and note in NOTES
            ),
            "progress": read_progress(entry.get("progress")) if state == "running" else None,
        }
    return states


def read_request(imports_dir: Path, import_id: str) -> dict[str, Any] | None:
    """An import's request as written here, checked; None when it is missing or not one."""
    request = read_object(imports_dir / f"{import_id}.json", REQUEST_MAX)
    if request is None:
        return None
    parts: Any = request.get("parts")
    checks = (
        request.get("id") == import_id,
        isinstance(request.get("name"), str),
        isinstance(request.get("size"), int),
        isinstance(request.get("by"), str),
        isinstance(request.get("created"), str),
        request.get("archive") == import_id + SUFFIXES.get(str(request.get("format")), "?"),
        isinstance(parts, list) and all(part in ("map", *PARTS) for part in cast(list[Any], parts)),
        PLAYER.fullmatch(str(request.get("player", ""))) is not None,
        INSTANCE.fullmatch(str(request.get("instance", "0" * 32))) is not None,
    )
    return request if all(checks) else None


def list_imports(imports_dir: Path, status_file: Path) -> list[Import]:
    """Every import with its state, the newest first; requests that are not one are left out."""
    try:
        with os.scandir(imports_dir) as entries:
            names = {entry.name for entry in entries if entry.is_file(follow_symlinks=False)}
    except OSError as error:
        raise Unreadable(f"{imports_dir}: {error.strerror}") from error
    states = read_status(status_file)
    found: list[Import] = []
    for name in names:
        import_id = name.removesuffix(".json")
        if not (name.endswith(".json") and ID.fullmatch(import_id)):
            continue
        request = read_request(imports_dir, import_id)
        if request is None:
            continue
        state = states.get(import_id, {"state": "queued", "message": "waiting", "notes": ()})
        found.append(
            Import(
                id=import_id,
                name=str(request["name"]),
                size=int(request["size"]),
                parts=tuple(str(part) for part in request["parts"]),
                by=str(request["by"]),
                created=str(request["created"]),
                state=str(state["state"]),
                message=str(state["message"]),
                notes=tuple(state["notes"]),
                cancel_asked=f"{import_id}.cancel" in names,
                progress=state.get("progress"),
            )
        )
    return sorted(found, key=lambda item: item.id, reverse=True)


def waiting(imports_dir: Path, status_file: Path) -> int:
    """How many imports are not finished (waiting or running)."""
    return sum(1 for item in list_imports(imports_dir, status_file) if item.state in ("queued", "running"))


def remove_stale(imports_dir: Path, now: float) -> None:
    """Removes uploads broken off (a crash) more than a day ago: incoming files, and archives
    whose request was never written."""
    packs.remove_stale(imports_dir, now, INCOMING)
    with os.scandir(imports_dir) as entries:
        names = {entry.name: entry for entry in entries}
    for name, entry in names.items():
        match = ARCHIVE.fullmatch(name)
        if match and f"{match.group(1)}.json" not in names and entry.is_file(follow_symlinks=False):
            if now - entry.stat(follow_symlinks=False).st_mtime > packs.INCOMING_STALE:
                with contextlib.suppress(OSError):
                    os.unlink(entry.path)


def create(path: Path) -> BinaryIO:
    """A new file of this process alone (never an existing file or a link), 0640."""
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o640)
    return os.fdopen(handle, "wb")


def write_json(path: Path, folder: int, name: str, data: dict[str, Any]) -> None:
    """Writes data as JSON to a new hidden file in the folder (path, open as folder) and links it
    to name, whole and in one step, never over another file; the hidden file goes either way."""
    written = path / f".incoming-{secrets.token_hex(8)}.json"
    made = False
    try:
        with create(written) as file:
            made = True
            file.write(json.dumps(data, indent=1).encode() + b"\n")
            file.flush()
            os.fsync(file.fileno())
        os.link(written.name, name, src_dir_fd=folder, dst_dir_fd=folder, follow_symlinks=False)
    finally:
        if made:
            with contextlib.suppress(OSError):
                os.unlink(written.name, dir_fd=folder)


class Incoming:
    """An archive being written: a hidden file in the folder, removed unless it is placed. Its
    first bytes must be a zip's or a gzip's (the kind its name says)."""

    def __init__(self, imports_dir: Path, limit: int, kind: str) -> None:
        self.imports_dir = imports_dir
        self.limit = limit
        self.kind = kind
        self.size = 0
        self.head = b""
        self.path = imports_dir / f".incoming-{secrets.token_hex(8)}"
        self.file = create(self.path)

    def write(self, chunk: bytes) -> None:
        """Appends a chunk; ImportRefused("large") beyond the limit, ("import_archive") when it
        does not start as its kind of archive does."""
        self.size += len(chunk)
        if self.size > self.limit:
            raise ImportRefused("large")
        if len(self.head) < SNIFF:
            self.head = (self.head + chunk)[:SNIFF]
            if len(self.head) == SNIFF and not self.sniffed():
                raise ImportRefused("import_archive")
        self.file.write(chunk)

    def sniffed(self) -> bool:
        """Whether the first bytes are those of the archive's kind."""
        return any(self.head.startswith(magic) and kind == self.kind for magic, kind in MAGIC.items())

    def place(self, import_id: str, request: dict[str, Any]) -> None:
        """Puts the archive at <id>.<kind> and then its request at <id>.json (place_file);
        ImportRefused when the file is no archive."""
        self.file.flush()
        os.fsync(self.file.fileno())
        self.file.close()
        if not self.sniffed():
            raise ImportRefused("import_archive")
        place_file(self.imports_dir, self.path, import_id, request)

    def discard(self) -> None:
        """Removes the file (when it was not placed)."""
        with contextlib.suppress(OSError):
            self.file.close()
        with contextlib.suppress(FileNotFoundError):
            os.unlink(self.path)


def sniffed_kind(path: Path, kind: str) -> bool:
    """Whether a whole file written starts as an archive of the kind does (a resumable upload's)."""
    with open(path, "rb") as file:
        head = file.read(SNIFF)
    return any(head.startswith(magic) and found == kind for magic, found in MAGIC.items())


def place_file(imports_dir: Path, path: Path, import_id: str, request: dict[str, Any]) -> None:
    """Puts a whole archive written beside its place (path, a hidden file of the folder) at its
    request's archive name and then the request at <id>.json, each whole and in one step, never
    over another file: no request without its archive, nor an archive without its request."""
    folder = os.open(imports_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.link(path.name, request["archive"], src_dir_fd=folder, dst_dir_fd=folder, follow_symlinks=False)
        os.unlink(path.name, dir_fd=folder)
        try:
            write_json(imports_dir, folder, f"{import_id}.json", request)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(request["archive"], dir_fd=folder)
            raise
        os.fsync(folder)
    finally:
        os.close(folder)


def has_room(imports_dir: Path, size: int, min_free: int) -> bool:
    """Whether an upload of size bytes leaves min_free bytes on the folder's disk."""
    return free_bytes(imports_dir) - size >= min_free


def cancel(imports_dir: Path, status_file: Path, import_id: str) -> None:
    """Asks the host not to run a waiting import (<id>.cancel); ImportRefused when there is no
    such import or it no longer waits."""
    found = next(
        (item for item in list_imports(imports_dir, status_file) if ID.fullmatch(import_id) and item.id == import_id),
        None,
    )
    if found is None:
        raise ImportRefused("import_missing")
    if found.state != "queued":
        raise ImportRefused("import_notqueued")
    # Asked twice (two maintainers at once): the marker is there either way.
    with contextlib.suppress(FileExistsError):
        create(imports_dir / f"{found.id}.cancel").close()
