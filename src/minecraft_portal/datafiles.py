"""A server's files page: the allowlisted folders (ROOTS) as the host mirrors them, read only
(SERVER_FILES_DIR/<id>/: index.json and a copy of each text file under tree/), and an edit of one
text file left for the host as a control request (action file_write) with the new text beside it
(edit-<16 hex>.txt in the control folder, named by the request). The portal never opens the server's own data: the host
copies what may be shown (never a mod, a jar, a secret) and does every write itself, again
checking the path, the version edited and the text (README.md, File contracts).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
import secrets
from pathlib import Path
from typing import Any, cast

from .control import TIME, text
from .security import Unreadable, read_capped

INDEX = "index.json"
INDEX_MAX = 1_000_000
TREE = "tree"
ENTRIES_MAX = 2000
# The folders the host may show, relative to the server's data.
ROOTS = ("config", "world/datapacks")
# A text file shown and edited at most this big; an edit's text likewise.
TEXT_MAX = 65_536
PATH_MAX = 200
DEPTH_MAX = 8
# A path's part: letters, digits and ._+- and spaces, not starting with "." (no hidden files, no ..).
PART = re.compile(r"^[A-Za-z0-9_+-][A-Za-z0-9 ._+-]{0,99}$")
# Never shown, also when the host lists them: code, and what may hold a secret (FabricProxy-Lite's
# forwarding secret among them).
REFUSED = re.compile(
    r"(?i)(\.(jar|class|so|dll|exe|sh|key|pem|p12|jks)$|secret|token|passw|credential|fabricproxy|forwarding)"
)
SHA256 = re.compile(r"^[0-9a-f]{64}$")


class FileRefused(ValueError):
    """An edit turned down; the message is a message key (ui.MESSAGES)."""


@dataclasses.dataclass(frozen=True)
class Entry:
    """A file the host lists: its path under the server's data, size in bytes, SHA-256 of its
    content (the version an edit names), and whether it is text the page may show."""

    path: str
    size: int
    sha256: str
    text: bool

    @property
    def folder(self) -> str:
        """Its folder ("config/fabric")."""
        return self.path.rpartition("/")[0]

    @property
    def name(self) -> str:
        """Its own name."""
        return self.path.rpartition("/")[2]


@dataclasses.dataclass(frozen=True)
class Index:
    """The host's listing of a server's files: the entries by path, when it was made."""

    entries: tuple[Entry, ...] = ()
    updated: str = ""

    def get(self, path: str) -> Entry | None:
        """The entry of this path, None for none."""
        return next((entry for entry in self.entries if entry.path == path), None)


def path_ok(path: str) -> bool:
    """Whether a path is one the page may name: under one of ROOTS, parts of PART, at most
    DEPTH_MAX deep and PATH_MAX long, no part ending in a space or ".", never one of REFUSED nor
    under a mods folder (any case)."""
    if not 0 < len(path) <= PATH_MAX or REFUSED.search(path):
        return False
    parts = path.split("/")
    if len(parts) > DEPTH_MAX or not all(PART.fullmatch(part) and part == part.rstrip(" .") for part in parts):
        return False
    return any(path.startswith(f"{root}/") for root in ROOTS) and "mods" not in path.lower().split("/")


def entry_of(value: Any) -> Entry | None:
    """An entry of the index, every field checked; None for one not as it should be."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    path, size, digest, is_text = fields.get("path"), fields.get("size"), fields.get("sha256"), fields.get("text")
    if not (isinstance(path, str) and path_ok(path) and isinstance(digest, str) and SHA256.fullmatch(digest)):
        return None
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        return None
    return Entry(path, size, digest, is_text is True and size <= TEXT_MAX)


def read_index(folder: Path | None, instance: str) -> Index | None:
    """The host's index of a server's files (None without SERVER_FILES_DIR, while it has none, or
    for one of another instance), its entries checked (others left out), sorted by path;
    Unreadable for a file that is no JSON."""
    if folder is None:
        return None
    raw = read_capped(folder / INDEX, INDEX_MAX)
    if raw is None:
        return None
    try:
        data: Any = json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise Unreadable(f"{folder / INDEX} is no JSON") from error
    content = cast(dict[str, Any], data) if isinstance(data, dict) else {}
    if content.get("v") != 1 or content.get("instance") != instance:
        return None
    listed: Any = content.get("files")
    found = [entry_of(item) for item in cast(list[Any], listed if isinstance(listed, list) else [])[:ENTRIES_MAX]]
    entries = sorted({entry.path: entry for entry in found if entry is not None}.values(), key=lambda e: e.path)
    return Index(tuple(entries), text(content.get("updated"), TIME))


def read_text(folder: Path, entry: Entry) -> str | None:
    """The host's copy of a text file (tree/<path>), opened part by part without following a
    link, when it is the version the index names and UTF-8 text without NUL; None otherwise."""
    if not entry.text:
        return None
    handle = os.open(folder / TREE, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        parts = entry.path.split("/")
        for part in parts[:-1]:
            following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=handle)
            os.close(handle)
            handle = following
        try:
            data = read_capped(Path(parts[-1]), TEXT_MAX, dir_fd=handle)
        except Unreadable:
            return None
    except OSError:
        return None
    finally:
        os.close(handle)
    if data is None or hashlib.sha256(data).hexdigest() != entry.sha256 or b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def edit_of(form: dict[str, str], index: Index | None) -> tuple[Entry, str]:
    """The edit a form asks for: a text file the index lists (file), the version it was shown at
    (base: FileRefused("file_changed") when the host lists another since) and its new text (at
    most TEXT_MAX bytes of UTF-8 without NUL, line ends as "\\n"); FileRefused otherwise."""
    if index is None:
        raise FileRefused("files_off")
    entry = index.get(form.get("file", ""))
    if entry is None or not entry.text:
        raise FileRefused("file_unknown")
    if form.get("base", "") != entry.sha256:
        raise FileRefused("file_changed")
    content = form.get("content", "").replace("\r\n", "\n")
    if "\0" in content or len(content.encode()) > TEXT_MAX:
        raise FileRefused("file_invalid")
    if hashlib.sha256(content.encode()).hexdigest() == entry.sha256:
        raise FileRefused("file_unchanged")
    return entry, content


def write_content(control_dir: Path, content: str) -> str:
    """Leaves an edit's text in the control folder before its request (edit-<16 hex>.txt, 0640,
    never over a file), so the host finds it whole when the request names it; returns its name."""
    name = f"edit-{secrets.token_hex(8)}.txt"
    folder = os.open(control_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        handle = os.open(
            name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o640, dir_fd=folder
        )
        with os.fdopen(handle, "wb") as file:
            file.write(content.encode())
            file.flush()
            os.fchmod(file.fileno(), 0o640)
            os.fsync(file.fileno())
        os.fsync(folder)
    finally:
        os.close(folder)
    return name


@dataclasses.dataclass
class Folder:
    """A folder of the files page's tree: its name as shown (a chain of folders holding nothing but
    one folder joined: "world/datapacks"), its path, its folders and files, and how many files it
    holds at any depth."""

    name: str
    path: str
    folders: list[Folder] = dataclasses.field(default_factory=list["Folder"])
    files: list[Entry] = dataclasses.field(default_factory=list[Entry])
    count: int = 0


def tree(index: Index) -> list[Folder]:
    """The index's entries as a tree of folders (the top ones first, each level's folders and files
    by name)."""
    top = Folder("", "")
    for entry in index.entries:
        folder = top
        for part in entry.folder.split("/"):
            found = next((each for each in folder.folders if each.name == part), None)
            if found is None:
                found = Folder(part, f"{folder.path}/{part}" if folder.path else part)
                folder.folders.append(found)
            folder = found
        folder.files.append(entry)

    def settle(folder: Folder) -> Folder:
        while not folder.files and len(folder.folders) == 1:
            inner = folder.folders[0]
            folder = Folder(f"{folder.name}/{inner.name}", inner.path, inner.folders, inner.files)
        folder.folders = sorted((settle(each) for each in folder.folders), key=lambda each: each.name)
        folder.files.sort(key=lambda entry: entry.name)
        folder.count = len(folder.files) + sum(each.count for each in folder.folders)
        return folder

    # Every listed path lies in a folder (ROOTS): the top holds folders alone.
    return sorted((settle(each) for each in top.folders), key=lambda each: each.name)
