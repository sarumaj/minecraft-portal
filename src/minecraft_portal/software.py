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
import functools
import json
import re
import zipfile
import zlib
from pathlib import Path
from typing import Any, cast

from .packs import INDEX, INDEX_MAX, find_pack
from .security import Unreadable

# The software a server may run, by the key the pages have a text for (loader_<key>).
LOADERS = ("vanilla", "fabric", "quilt", "forge", "neoforge", "paper", "purpur")
# A modpack index's dependency for each loader (Modrinth's .mrpack format).
INDEX_LOADERS = {"fabric-loader": "fabric", "quilt-loader": "quilt", "forge": "forge", "neoforge": "neoforge"}
VERSION = re.compile(r"^[0-9A-Za-z._+-]{1,32}$")
# CURRENT.txt's line for a server without a modpack (an upload's name always ends in .mrpack).
VANILLA = re.compile(r"^vanilla ([0-9A-Za-z._+-]{1,32})$")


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
    match = VANILLA.fullmatch(current or "")
    return match.group(1) if match else ""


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


@functools.lru_cache(maxsize=64)
def cached_index(path: str, size: int, mtime_ns: int) -> Software:
    """An upload's software, read once per file as it is (its path, size and time)."""
    del size, mtime_ns  # the cache's key alone: a file replaced under the name is read again
    try:
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo(INDEX)
            if info.file_size > INDEX_MAX:
                return Software()
            with archive.open(info) as file:
                data = file.read(INDEX_MAX + 1)
    except (
        KeyError,
        zipfile.BadZipFile,
        zipfile.LargeZipFile,
        OSError,
        RuntimeError,
        NotImplementedError,
        EOFError,
        zlib.error,
    ):
        return Software()
    return from_index(data) if len(data) <= INDEX_MAX else Software()


def upload_software(packs_dir: Path | None, name: str | None) -> Software:
    """The software of the upload of exactly this name (listed in the packs folder), else none."""
    if packs_dir is None or not name:
        return Software()
    try:
        pack = find_pack(packs_dir, name)
        if pack is None:
            return Software()
        info = (packs_dir / pack.name).stat(follow_symlinks=False)
    except Unreadable, OSError:
        return Software()
    return cached_index(str(packs_dir / pack.name), info.st_size, info.st_mtime_ns)


def observed(
    status: Software,
    current: str | None,
    packs_dir: Path | None,
    target: Software | None = None,
    *,
    modpack: bool = False,
) -> Software:
    """What the server runs (the module's order): the control status's (modpack: it says the server
    runs an upload, so CURRENT.txt's vanilla line is an old one), CURRENT.txt (current:
    packs.current_pack's answer), the index of the upload it names, the mod target."""
    found = status
    vanilla = "" if modpack else vanilla_version(current)
    if vanilla:
        found = found.filled(Software("vanilla", vanilla))
    elif found.loader != "vanilla":
        found = found.filled(upload_software(packs_dir, current))
    if target is not None and found.loader != "vanilla":
        found = found.filled(target)
    return found
