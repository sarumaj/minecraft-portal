"""What a server runs: its software (vanilla, a mod loader, later Paper) and its Minecraft
version, as the host observes it. The pages never guess from what the portal asked for: they
take, in this order,

1. the control status's server entry (``software``, ``loader``, ``loader_version``, ``version``),
   which the host's control job rewrites every minute from the server it runs;
2. the pack job's CURRENT.txt ("The server runs vanilla <version>" for a server without a
   modpack);
3. the index (modrinth.index.json) of the upload CURRENT.txt names: its ``dependencies``;
4. the servers job's mod target (servers-status ``mods``: the modpack's loader and version).

Each source fills only what the ones before left unknown, so a host that writes fewer fields (or
none of the newer ones) shows less, never something wrong.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import zipfile
import zlib
from pathlib import Path
from typing import Any, BinaryIO, cast

from .packs import INDEX, INDEX_MAX, SUFFIX, find_pack, open_listed
from .security import Unreadable

# The software a server may run, by the key the pages have a text for (loader_<key>).
LOADERS = ("vanilla", "fabric", "quilt", "forge", "neoforge", "paper", "purpur")
# A modpack index's dependency for each loader (Modrinth's .mrpack format).
INDEX_LOADERS = {"fabric-loader": "fabric", "quilt-loader": "quilt", "forge": "forge", "neoforge": "neoforge"}
VERSION = re.compile(r"^[0-9A-Za-z._+-]{1,32}$")
# CURRENT.txt's line for a server without a modpack (an upload's name always ends in .mrpack):
# vanilla, Paper or Purpur and the Minecraft version.
VANILLA = re.compile(r"^vanilla ([0-9A-Za-z._+-]{1,32})$")
CHOSEN = re.compile(r"^(vanilla|paper|purpur) ([0-9A-Za-z._+-]{1,32})$")
# The software that runs no modpack (no loader's version from an upload, no mod target).
PLAIN = ("vanilla", "paper", "purpur")
# A modpack's file that comes from Modrinth: its project's id in its download's address.
CDN_PROJECT = re.compile(r"^https://cdn\.modrinth\.com/data/([0-9A-Za-z]{8})/versions/")


@dataclasses.dataclass(frozen=True)
class Software:
    """A server's software: loader (a key of LOADERS, "" not known), its Minecraft version and
    the loader's own version ("" not known)."""

    loader: str = ""
    minecraft: str = ""
    loader_version: str = ""

    @property
    def known(self) -> bool:
        """Whether anything of it is known."""
        return bool(self.loader or self.minecraft)

    def filled(self, other: Software) -> Software:
        """This one, with what it leaves unknown taken from other (the loader's version only
        with the same loader)."""
        loader = self.loader or other.loader
        same = not other.loader or other.loader == loader
        return Software(
            loader,
            self.minecraft or other.minecraft,
            self.loader_version or (other.loader_version if same else ""),
        )


def version_text(value: Any) -> str:
    """A version as the host writes it, else ""."""
    return value if isinstance(value, str) and VERSION.fullmatch(value) else ""


def vanilla_version(current: str | None) -> str:
    """The Minecraft version of CURRENT.txt's vanilla line (packs.current_pack's name for it),
    "" for an upload's name or none."""
    if not current or current.casefold().endswith(SUFFIX):
        return ""
    match = VANILLA.fullmatch(current)
    return match.group(1) if match else ""


def current_software(current: str | None) -> Software:
    """The software and Minecraft version of CURRENT.txt's line for a server without a modpack
    ("vanilla 26.1", "paper 1.21.11"), none for an upload's name or none."""
    if not current or current.casefold().endswith(SUFFIX):
        return Software()
    match = CHOSEN.fullmatch(current)
    return Software(match.group(1), match.group(2)) if match else Software()


def from_status(software: Any, loader: Any, loader_version: Any, version: Any) -> Software:
    """The control status's fields: software "vanilla" (or a loader's key) names it; "modpack"
    leaves the loader to loader (a key of LOADERS but vanilla), else to the sources after it."""
    named = software if isinstance(software, str) and software in LOADERS else ""
    if not named and loader in LOADERS and loader != "vanilla":
        named = str(loader)
    return Software(named, version_text(version), version_text(loader_version) if named != "vanilla" else "")


def from_index(data: bytes) -> Software:
    """A modpack index's Minecraft version and loader (its dependencies), what it names."""
    try:
        index: Any = json.loads(data)
    except ValueError, RecursionError:
        return Software()
    dependencies: Any = cast(dict[str, Any], index).get("dependencies") if isinstance(index, dict) else None
    if not isinstance(dependencies, dict):
        return Software()
    found = cast(dict[str, Any], dependencies)
    loader, loader_version = next(
        ((key, version_text(found[name])) for name, key in INDEX_LOADERS.items() if name in found), ("", "")
    )
    return Software(loader, version_text(found.get("minecraft")), loader_version)


def projects_of(data: bytes) -> frozenset[str]:
    """The Modrinth projects a modpack index's files come from (their downloads' addresses), but
    those the server does not load (env.server "unsupported": a client's mod alone)."""
    try:
        index: Any = json.loads(data)
    except ValueError, RecursionError:
        return frozenset()
    files: Any = cast(dict[str, Any], index).get("files") if isinstance(index, dict) else None
    found: set[str] = set()
    for item in cast(list[Any], files) if isinstance(files, list) else []:
        entry: dict[str, Any] = cast(dict[str, Any], item) if isinstance(item, dict) else {}
        env: Any = entry.get("env")
        if isinstance(env, dict) and cast(dict[str, Any], env).get("server") == "unsupported":
            continue
        downloads: Any = entry.get("downloads")
        for address in cast(list[Any], downloads) if isinstance(downloads, list) else []:
            match = CDN_PROJECT.match(address) if isinstance(address, str) else None
            if match:
                found.add(match.group(1))
    return frozenset(found)


@dataclasses.dataclass(frozen=True)
class Index:
    """What an upload's index says: its software and the Modrinth projects its files come from."""

    software: Software
    projects: frozenset[str] = frozenset()


# The uploads' indexes read before, by the file's identity (device, inode, size, change and
# modification times): a file replaced under its name, even with the same size and time, is read
# again. Only what was read whole is kept (a failure is tried again), at most CACHE_MAX.
CACHE: dict[tuple[int, ...], Index] = {}
CACHE_MAX = 64


def read_index(file: BinaryIO) -> Index | None:
    """An opened upload's index; None when it cannot be read (no zip, no index, too large)."""
    try:
        with zipfile.ZipFile(file) as archive:
            info = archive.getinfo(INDEX)
            if info.file_size > INDEX_MAX:
                return None
            with archive.open(info) as member:
                data = member.read(INDEX_MAX + 1)
    except (
        KeyError,
        ValueError,
        zipfile.BadZipFile,
        zipfile.LargeZipFile,
        OSError,
        RuntimeError,
        NotImplementedError,
        EOFError,
        zlib.error,
    ):
        return None
    return Index(from_index(data), projects_of(data)) if len(data) <= INDEX_MAX else None


def upload_software(packs_dir: Path | None, name: str | None) -> Software:
    """The software of the upload of exactly this name (upload_index), else none."""
    return upload_index(packs_dir, name).software


def upload_index(packs_dir: Path | None, name: str | None) -> Index:
    """The index of the upload of exactly this name (listed in the packs folder, opened never
    through a link: packs.open_listed), else an empty one."""
    if packs_dir is None or not name:
        return Index(Software())
    try:
        pack = find_pack(packs_dir, name)
    except Unreadable:
        return Index(Software())
    opened = None if pack is None else open_listed(packs_dir / pack.name)
    if opened is None:
        return Index(Software())
    file = opened[0]
    with file:
        info = os.fstat(file.fileno())
        key = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        if key in CACHE:
            return CACHE[key]
        found = read_index(file)
    if found is None:
        return Index(Software())
    if len(CACHE) >= CACHE_MAX:
        CACHE.clear()
    CACHE[key] = found
    return found


def observed(
    status: Software,
    current: str | None,
    packs_dir: Path | None,
    target: Software | None = None,
    *,
    modpack: bool = False,
) -> Software:
    """What the server runs (the module's order): the control status's (modpack: it says the server
    runs an upload, so CURRENT.txt's vanilla, Paper or Purpur line is an old one), CURRENT.txt (current:
    packs.current_pack's answer), the index of the upload it names, the mod target."""
    found = status
    chosen = Software() if modpack else current_software(current)
    if chosen.known:
        found = found.filled(chosen)
    elif found.loader not in PLAIN:
        found = found.filled(upload_software(packs_dir, current))
    if target is not None and found.loader not in PLAIN:
        found = found.filled(target)
    return found


RELEASE = re.compile(r"^\d{1,4}(\.\d{1,4}){1,3}$")


def release(version: str) -> tuple[int, ...] | None:
    """A release's numbers ("1.21.11" → (1, 21, 11), "26.1" → (26, 1)), None for anything else
    (a snapshot, a release candidate): the order the host's downgrade check uses."""
    return tuple(int(part) for part in version.split(".")) if RELEASE.fullmatch(version) else None


def refused_for_world(version: str, world: str) -> bool:
    """Whether the host refuses version for a world last saved by world (its downgrade check): a
    release older than the world's; for a world of no release (a snapshot), every other version.
    An unknown world ("") or version ("": the newest) refuses nothing here (the host decides)."""
    if not world or not version or version == world:
        return False
    found, saved = release(version), release(world)
    if saved is None:
        return True
    return found is None or found < saved
