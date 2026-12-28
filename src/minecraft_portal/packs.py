"""The modpacks folder (PACKS_DIR), shared with the host's pack job: the .mrpack files
the maintainers upload, and CURRENT.txt, which the pack job writes ("The server runs <name>").
The pack job puts the server on the newest valid upload (by modification time), so an upload
is written beside its place under a hidden name and linked into place whole, and a deletion
never takes the pack the server runs. Only .mrpack files and CURRENT.txt belong in the folder.
"""

from __future__ import annotations

import contextlib
import dataclasses
import fcntl
import json
import os
import re
import secrets
import stat
import time
import zipfile
import zlib
from collections.abc import Generator
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, cast

from .security import Unreadable, read_capped

SUFFIX = ".mrpack"
INDEX = "modrinth.index.json"
CURRENT = "CURRENT.txt"
# The maintainers' choice of vanilla (no modpack) in the folder, the pack job's to read: when it is
# newer than the newest upload the server runs vanilla.
VANILLA = "VANILLA.json"
# The same for Paper and Purpur ({"v": 1, "software": "paper"|"purpur", "version": "<v>"}): the newest
# of the uploads and the two choices wins; the portal keeps at most one of the two.
SOFTWARE = "SOFTWARE.json"
CHOICES = (VANILLA, SOFTWARE)
# The server's icon (icons.py: a PNG written here, never an upload's bytes), which the host copies
# into the server's data as server-icon.png; the pack job keeps it in the folder.
ICON = "ICON.png"
CHOICE_VERSION = re.compile(r"^[0-9A-Za-z._+-]{1,32}$")
# the pack job's marker, in its applied folder, of a modpack the server did not become
# healthy with (the server's copy's name).
FAILED = ".failed"
# An upload's name: letters, digits, space, ".", "_", "+", "-" (as the Modrinth App names its
# exports), starting with a letter or digit, no "..", ending in .mrpack.
UPLOAD_NAME = re.compile(r"^(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9 ._+-]{0,95}\.mrpack$")
# The files an upload is written to until it is whole: hidden (the pack job passes over hidden
# names) and ending in .mrpack (the pack job removes everything else from the folder).
INCOMING = re.compile(r"^\.incoming-[0-9a-f]{16}\.mrpack$")
INCOMING_STALE = 86400
INDEX_MAX = 16_000_000
ENTRIES_MAX = 100_000
CHUNK = 1 << 16


class PackRefused(Exception):
    """An upload or a deletion turned down; the message is a message key (ui.MESSAGES)."""


@dataclasses.dataclass(frozen=True)
class Pack:
    """An uploaded modpack: its name, size and upload time (modification time)."""

    name: str
    size: int
    mtime: float


def list_packs(packs_dir: Path) -> list[Pack]:
    """The .mrpack files at the top of the folder, newest first (as the pack job orders
    them: modification time, then name); hidden files, links and folders are left out."""
    packs: list[Pack] = []
    try:
        with os.scandir(packs_dir) as entries:
            for entry in entries:
                if entry.name.startswith(".") or not entry.name.lower().endswith(SUFFIX):
                    continue
                if not entry.is_file(follow_symlinks=False):
                    continue
                info = entry.stat(follow_symlinks=False)
                packs.append(Pack(entry.name, info.st_size, info.st_mtime))
    except OSError as error:
        raise Unreadable(f"{packs_dir}: {error.strerror}") from error
    return sorted(packs, key=lambda pack: (pack.mtime, pack.name), reverse=True)


def find_pack(packs_dir: Path, name: str) -> Pack | None:
    """The listed pack of exactly this name (no path is ever made from a name not listed)."""
    return next((pack for pack in list_packs(packs_dir) if pack.name == name), None)


def current_pack(packs_dir: Path) -> str | None:
    """The upload the server runs, from the pack job's CURRENT.txt: its name, "" when the
    server has no modpack yet, None while that is not known (no file, or not understood)."""
    try:
        data = read_capped(packs_dir / CURRENT, 4096)
    except Unreadable:
        return None
    if data is None:
        return None
    text = data.decode("utf-8", "replace").strip()
    if text == "The server has no modpack yet":
        return ""
    match = re.fullmatch(r"The server runs (.+)", text)
    return match.group(1) if match else None


def chosen_file(packs_dir: Path) -> tuple[str, float] | None:
    """The newest choice file (VANILLA.json or SOFTWARE.json, a regular file) with its modification
    time, None when there is none (or it cannot be read)."""
    found: list[tuple[float, str]] = []
    for name in CHOICES:
        try:
            info = (packs_dir / name).stat(follow_symlinks=False)
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode):
            found.append((info.st_mtime, name))
    if not found:
        return None
    when, name = max(found)
    return name, when


def vanilla_chosen(packs_dir: Path) -> float | None:
    """When a software was chosen instead of a modpack (the newest choice file's modification
    time), None when none was (or that cannot be read)."""
    found = chosen_file(packs_dir)
    return None if found is None else found[1]


def chosen_software(packs_dir: Path) -> str:
    """Which software the newest choice names: "vanilla" for VANILLA.json, SOFTWARE.json's
    "paper" or "purpur" (read as untrusted: a regular file of at most 4 KB, never followed, of
    contract v1 with a version), "" for none or one not understood."""
    found = chosen_file(packs_dir)
    if found is None:
        return ""
    if found[0] == VANILLA:
        return "vanilla"
    try:
        data: Any = json.loads(read_capped(packs_dir / SOFTWARE, 4096) or b"null")
    except Unreadable, ValueError, RecursionError:
        return ""
    if not isinstance(data, dict):
        return ""
    fields = cast(dict[str, Any], data)
    named, version = fields.get("software"), fields.get("version")
    if fields.get("v") != 1 or named not in ("paper", "purpur"):
        return ""
    return str(named) if isinstance(version, str) and CHOICE_VERSION.fullmatch(version) else ""


def choice_in_force(packs_dir: Path) -> bool:
    """Whether the choice of vanilla is in force: newer than the newest upload (an upload after
    it wins)."""
    chosen, listed = vanilla_chosen(packs_dir), list_packs(packs_dir)
    return chosen is not None and (not listed or chosen > listed[0].mtime)


def safe_name(name: str) -> str:
    """The name the pack job gives the server's copy of an upload (its safe_name)."""
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", PurePosixPath(name).stem).strip("._") or "modpack"
    return f"{stem}.mrpack"


def failed_pack(applied_dir: Path | None) -> str:
    """The server's copy's name of the modpack the server did not become healthy with
    (the pack job's marker), or ""."""
    if applied_dir is None:
        return ""
    try:
        data = read_capped(applied_dir / FAILED, 4096)
    except Unreadable:
        return ""
    return data.decode("utf-8", "replace").strip() if data else ""


def check_modpack(path: Path) -> str:  # pylint: disable=too-many-return-statements  # one per problem
    """ "" when the file is a Modrinth modpack for Minecraft (a zip with a modrinth.index.json
    naming the game, every path inside it relative and within it), else a message key."""
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            if len(infos) > ENTRIES_MAX:
                return "zip"
            if any(not safe_path(info.filename) for info in infos):
                return "traversal"
            try:
                info = archive.getinfo(INDEX)
            except KeyError:
                return "index"
            if info.file_size > INDEX_MAX:
                return "index"
            with archive.open(info) as file:
                data = file.read(INDEX_MAX + 1)
    except zipfile.BadZipFile, zipfile.LargeZipFile, OSError, RuntimeError, NotImplementedError, EOFError, zlib.error:
        return "zip"
    if len(data) > INDEX_MAX:
        return "index"
    try:
        index: Any = json.loads(data)
    except ValueError, RecursionError:
        return "index"
    if not isinstance(index, dict):
        return "index"
    fields = cast(dict[str, Any], index)
    if fields.get("game") != "minecraft" or not isinstance(fields.get("files", []), list):
        return "index"
    for item in cast(list[Any], fields.get("files", [])):
        path_value: Any = cast(dict[str, Any], item).get("path") if isinstance(item, dict) else None
        if not isinstance(path_value, str) or not safe_path(path_value):
            return "traversal"
    return ""


def safe_path(name: str) -> bool:
    """Whether a path inside a modpack stays within where it is unpacked: relative, no "..",
    no backslash, no drive."""
    if not name or name.startswith("/") or "\\" in name or "\0" in name:
        return False
    parts = PurePosixPath(name).parts
    return ".." not in parts and not (parts and ":" in parts[0])


@contextlib.contextmanager
def locked(packs_dir: Path) -> Generator[int]:
    """The folder, open and locked (flock on the folder itself: no lock file, which
    the pack job would remove), for a change by this mode (also the control folder's), never
    through a link (a server's folder that is one would send the change to another's);
    Unreadable when it cannot be opened."""
    try:
        handle = os.open(packs_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError as error:
        raise Unreadable(f"{packs_dir}: {error.strerror}") from error
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield handle
    finally:
        os.close(handle)


def free_bytes(packs_dir: Path) -> int:
    """The space left for an upload."""
    info = os.statvfs(packs_dir)
    return info.f_bavail * info.f_frsize


def remove_stale(packs_dir: Path, now: float, incoming: re.Pattern[str] = INCOMING) -> None:
    """Removes uploads broken off (a crash) more than a day ago: the files whose names are
    incoming's (an upload's, by default a pack's)."""
    with os.scandir(packs_dir) as entries:
        for entry in entries:
            if incoming.fullmatch(entry.name) and entry.is_file(follow_symlinks=False):
                if now - entry.stat(follow_symlinks=False).st_mtime > INCOMING_STALE:
                    with contextlib.suppress(OSError):
                        os.unlink(entry.path)


class Incoming:
    """An upload being written: a hidden file in the folder, made by this process alone (never
    an existing file or a link), removed unless it is placed."""

    def __init__(self, packs_dir: Path, limit: int) -> None:
        self.packs_dir = packs_dir
        self.limit = limit
        self.size = 0
        self.path = packs_dir / f".incoming-{secrets.token_hex(8)}{SUFFIX}"
        handle = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o640)
        self.file: BinaryIO = os.fdopen(handle, "wb")

    def write(self, chunk: bytes) -> None:
        """Appends a chunk; PackRefused("large") beyond the limit."""
        self.size += len(chunk)
        if self.size > self.limit:
            raise PackRefused("large")
        self.file.write(chunk)

    def place(self, name: str) -> None:
        """Checks the whole file and puts it at name (place_file); PackRefused otherwise."""
        self.file.flush()
        os.fsync(self.file.fileno())
        self.file.close()
        place_file(self.packs_dir, self.path, name)

    def discard(self) -> None:
        """Removes the file (when it was not placed)."""
        with contextlib.suppress(OSError):
            self.file.close()
        with contextlib.suppress(FileNotFoundError):
            os.unlink(self.path)


def place_file(packs_dir: Path, path: Path, name: str) -> None:
    """Checks a whole upload written beside its place (path, a hidden file of the folder: an
    upload's, a resumable upload's) and puts it at name, in one step and never over another file
    (also none whose name differs only in case); PackRefused otherwise (path then stays)."""
    problem = check_modpack(path)
    if problem:
        raise PackRefused(problem)
    os.chmod(path, 0o640)
    with locked(packs_dir) as folder:
        if any(pack.name.casefold() == name.casefold() for pack in list_packs(packs_dir)):
            raise PackRefused("exists")
        # Its time is the upload's end: the pack job takes the newest.
        os.utime(path)
        try:
            os.link(path.name, name, src_dir_fd=folder, dst_dir_fd=folder, follow_symlinks=False)
        except FileExistsError as error:
            raise PackRefused("exists") from error
        # Placed: what follows is tidying, which must not report the upload as failed.
        with contextlib.suppress(OSError):
            os.unlink(path.name, dir_fd=folder)
            os.fsync(folder)


def delete_pack(packs_dir: Path, name: str) -> None:
    """Deletes an uploaded pack; PackRefused when it is not listed, is the one the server runs,
    or which one that is is not known."""
    with locked(packs_dir) as folder:
        pack = find_pack(packs_dir, name)
        if pack is None:
            raise PackRefused("missing")
        current = current_pack(packs_dir)
        if current is None:
            raise PackRefused("nocurrent")
        if current and current.casefold() == pack.name.casefold():
            raise PackRefused("current")
        info = os.stat(pack.name, dir_fd=folder, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode):
            raise PackRefused("missing")
        os.unlink(pack.name, dir_fd=folder)
        os.fsync(folder)


def choose_software(packs_dir: Path, software: str, version: str) -> None:
    """Writes the maintainers' choice of a software instead of a modpack: vanilla as VANILLA.json
    ({"v": 1, "version": version}, "" the newest the host supports), Paper or Purpur as
    SOFTWARE.json ({"v": 1, "software": software, "version": version}); whole and at once (a hidden
    upload's name the pack job passes over, renamed into place over an earlier choice), 0640, as of
    now and newer than every upload, so the server switches to it; the other choice file removed.
    The software and version are the caller's to check."""
    name, other = (VANILLA, SOFTWARE) if software == "vanilla" else (SOFTWARE, VANILLA)
    content: dict[str, Any] = {"v": 1, "version": version}
    if software != "vanilla":
        content = {"v": 1, "software": software, "version": version}
    data = json.dumps(content).encode()
    with locked(packs_dir) as folder:
        temp = f".incoming-{secrets.token_hex(8)}{SUFFIX}"
        try:
            write_new(folder, temp, data)
            # Newer than every upload and earlier choice, also one stamped as now or later (the
            # pack job takes the newest by modification time; a tie would be the other's), so an
            # earlier choice left behind (a failure before its removal below) never wins.
            chosen = chosen_file(packs_dir)
            newest = max([pack.mtime for pack in list_packs(packs_dir)] + [chosen[1] if chosen else 0.0])
            stamp = max(time.time(), newest + 1)
            os.utime(temp, (stamp, stamp), dir_fd=folder, follow_symlinks=False)
            os.rename(temp, name, src_dir_fd=folder, dst_dir_fd=folder)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(temp, dir_fd=folder)
            raise
        remove_regular(folder, other)
        os.fsync(folder)


def write_new(folder: int, name: str, data: bytes) -> None:
    """A new file of the folder (never over one, never through a link), written whole, 0640, and
    synced; the caller renames it into place, or removes it after a failure."""
    handle = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o640, dir_fd=folder)
    with os.fdopen(handle, "wb") as file:
        file.write(data)
        file.flush()
        os.fchmod(file.fileno(), 0o640)
        os.fsync(file.fileno())


def replace(folder: int, temp: str, name: str, data: bytes) -> None:
    """The folder's (an open descriptor, locked) file of this name replaced whole and at once by
    data: written as temp (write_new), renamed over it, the folder synced; temp removed after a
    failure."""
    try:
        write_new(folder, temp, data)
        os.rename(temp, name, src_dir_fd=folder, dst_dir_fd=folder)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp, dir_fd=folder)
        raise
    os.fsync(folder)


def remove_regular(folder: int, name: str) -> bool:
    """Removes the folder's (an open descriptor) file of this name when it is a regular file
    (never a link or anything else); whether it did."""
    try:
        info = os.stat(name, dir_fd=folder, follow_symlinks=False)
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(info.st_mode):
        return False
    os.unlink(name, dir_fd=folder)
    return True


def clear_vanilla(packs_dir: Path) -> None:
    """Takes the choice of a software back (VANILLA.json and SOFTWARE.json removed): the server
    goes back to the newest upload. PackRefused("vanilla_missing") when there is none (or none
    is a regular file)."""
    with locked(packs_dir) as folder:
        removed = [remove_regular(folder, name) for name in CHOICES]
        if not any(removed):
            raise PackRefused("vanilla_missing")
        os.fsync(folder)


def write_icon(packs_dir: Path, data: bytes) -> None:
    """The server's icon (icons.clean's PNG) written whole as ICON (a hidden name first, renamed
    over the earlier one), 0640."""
    with locked(packs_dir) as folder:
        replace(folder, f".incoming-{secrets.token_hex(8)}{SUFFIX}", ICON, data)


def remove_icon(packs_dir: Path) -> None:
    """The server's icon removed; PackRefused("icon_missing") when there is none."""
    with locked(packs_dir) as folder:
        if not remove_regular(folder, ICON):
            raise PackRefused("icon_missing")
        os.fsync(folder)


def read_icon(packs_dir: Path, most: int) -> tuple[bytes, float] | None:
    """The server's icon and when it was written, None when there is none (or it is no regular
    file, or larger than most); never through a link (the server's folder's nor the icon's)."""
    try:
        folder = os.open(packs_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError:
        return None
    try:
        handle = os.open(ICON, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=folder)
    except OSError:
        return None
    finally:
        os.close(folder)
    with os.fdopen(handle, "rb") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > most:
            return None
        return file.read(most), info.st_mtime


def open_pack(packs_dir: Path, name: str) -> tuple[BinaryIO, int] | None:
    """A listed pack opened for its download, with its size; None when there is none."""
    pack = find_pack(packs_dir, name)
    return None if pack is None else open_listed(packs_dir / pack.name)


def open_listed(path: Path) -> tuple[BinaryIO, int] | None:
    """A file a listing has (a pack, a backup) opened for its download, never through a link,
    with its size; None when it is no longer a regular file there."""
    try:
        handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError:
        return None
    file = os.fdopen(handle, "rb")
    info = os.fstat(file.fileno())
    if not stat.S_ISREG(info.st_mode):
        file.close()
        return None
    return file, info.st_size
