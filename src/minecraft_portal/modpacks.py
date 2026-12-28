"""Modpacks from Modrinth's catalogue: view searches Fabric modpacks and lists a modpack's
versions with their file, each offered signed; the packs mode checks the signature and leaves a
fetch request for the host (packs/<id>/FETCH.json), which downloads the file from Modrinth's CDN,
checks its size and SHA-512 and places it as an upload (README.md, File contracts). Offered only
while servers-status says the host fetches (modpack_fetch). Neither view nor packs downloads a
modpack itself."""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import hmac
import json
import os
import re
import secrets
import urllib.parse
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

from .control import TIME, USER, text
from .imports import stamp
from .mods import OFFER_SECONDS, OFFSET_MAX, PAGE, PROJECT, SIGNATURE
from .mods import VERSIONS_MAX, Hit, Modrinth, SearchPage, page_of, title_ok, version_base
from .packs import UPLOAD_NAME, PackRefused, locked, write_new
from .security import read_capped
from .servers import Server

# The loader of the modpacks the host takes (it refuses others, packs.check_modpack's not_fabric).
LOADER = "fabric"
FETCH = "FETCH.json"
RESULT = "FETCH.result.json"
FILE_MAX = 16_000
# Modrinth's CDN address of a version's file: its project's and version's folder, a .mrpack.
CDN = re.compile(
    r"^https://cdn\.modrinth\.com/data/([A-Za-z0-9]{8})/versions/([A-Za-z0-9]{8})/([A-Za-z0-9._~%+-]{1,200}\.mrpack)$"
)
SHA512 = re.compile(r"^[0-9a-f]{128}$")
OFFER_FIELDS = ("project", "version", "title", "version_number", "url", "sha512", "size", "name")
# The host's reasons a fetch failed (FETCH.result.json), each with its text (fetch_failed_<reason>).
REASONS = ("too_big", "hash", "download", "name", "exists")
GAMES_SHOWN = 4


@dataclasses.dataclass(frozen=True)
class PackVersion:  # pylint: disable=too-many-instance-attributes  # a version and its file, field by field
    """A modpack's version as the catalogue offers it: its id, number, type, the day it came out,
    the Minecraft versions it is for (at most GAMES_SHOWN), and its primary file (address,
    SHA-512, size in bytes, the name it gets as an upload)."""

    id: str
    number: str
    type: str
    published: str
    games: tuple[str, ...]
    url: str
    sha512: str
    size: int
    name: str


@dataclasses.dataclass(frozen=True)
class Fetch:
    """The fetch the host has not done yet (FETCH.json): what, by whom, when."""

    title: str
    version_number: str
    by: str
    at: str


@dataclasses.dataclass(frozen=True)
class Result:
    """The host's last fetch (FETCH.result.json): done or failed (with a reason of REASONS), the
    upload's name, when."""

    result: str
    reason: str
    name: str
    at: str


def search_params(query: str, offset: int, page: int, most: int) -> dict[str, str]:
    """A search's query: Fabric modpacks that run on a server, by relevance to the query, the most
    downloaded without one."""
    facets = [["project_type:modpack"], [f"categories:{LOADER}"], ["server_side:required", "server_side:optional"]]
    return {
        "query": query,
        "facets": json.dumps(facets, separators=(",", ":")),
        "index": "relevance" if query else "downloads",
        "limit": str(page),
        "offset": str(max(0, min(offset, most))),
    }


def upload_name(file_name: str) -> str:
    """The upload name of Modrinth's file name (unquoted, other characters as "_"), "" when none
    fits packs.UPLOAD_NAME."""
    name = urllib.parse.unquote(file_name)
    stem = re.sub(r"[^A-Za-z0-9 ._+-]+", "_", name[: -len(".mrpack")]).strip(" ._-+")
    stem = re.sub(r"\.{2,}", ".", stem)[:90].rstrip(" .")
    name = f"{stem}.mrpack"
    return name if UPLOAD_NAME.fullmatch(name) else ""


def file_of(value: Any, project: str, version: str, most: int) -> tuple[str, str, int, str] | None:
    """A version's primary file (else its only one): its address at Modrinth's CDN for this
    project and version, SHA-512, size (1 to most bytes) and upload name; None for another."""
    files = [cast(dict[str, Any], item) for item in cast(list[Any], value if isinstance(value, list) else [])
             if isinstance(item, dict)]  # fmt: skip
    chosen = next((item for item in files if item.get("primary") is True), files[0] if len(files) == 1 else None)
    if chosen is None:
        return None
    url, size, hashes = chosen.get("url"), chosen.get("size"), chosen.get("hashes")
    found = CDN.fullmatch(url) if isinstance(url, str) else None
    digest = cast(dict[str, Any], hashes).get("sha512") if isinstance(hashes, dict) else None
    if found is None or found.group(1) != project or found.group(2) != version:
        return None
    if not isinstance(size, int) or isinstance(size, bool) or not 0 < size <= most:
        return None
    if not isinstance(digest, str) or not SHA512.fullmatch(digest):
        return None
    name = upload_name(found.group(3))
    return (str(url), digest, size, name) if name else None


def version_of(value: Any, project: str, most: int) -> PackVersion | None:
    """A Fabric modpack's version with a file the host may fetch (at most most bytes), every field
    checked; None for another."""
    base = version_base(value, (LOADER,))
    if base is None:
        return None
    version, fields = base
    found = file_of(fields.get("files"), project, version.id, most)
    if found is None:
        return None
    games: Any = fields.get("game_versions")
    listed = [game for game in cast(list[Any], games if isinstance(games, list) else [])
              if isinstance(game, str) and re.fullmatch(r"[0-9A-Za-z._+-]{1,32}", game)]  # fmt: skip
    return PackVersion(
        version.id, version.number, version.type, version.published, tuple(listed[-GAMES_SHOWN:]), *found
    )


class Catalogue:
    """Modrinth's modpacks, through view's client of the API (its answers kept, its limits)."""

    def __init__(self, modrinth: Modrinth) -> None:
        self.modrinth = modrinth

    def search_page(self, query: str, offset: int, allow: Callable[[], bool] | None = None) -> SearchPage:
        """A page of Fabric modpacks that run on a server."""
        return page_of(self.modrinth.get("/search", search_params(query, offset, PAGE, OFFSET_MAX), allow), offset)

    def project(self, project: str, allow: Callable[[], bool] | None = None) -> Hit | None:
        """A modpack by its id (None when Modrinth has none, or it is no modpack a server runs)."""
        return self.modrinth.project(project, allow, "modpack")

    def versions(self, project: str, most: int, allow: Callable[[], bool] | None = None) -> tuple[PackVersion, ...]:
        """The modpack's Fabric versions with a file the host may fetch, the newest first (at most
        mods.VERSIONS_MAX)."""
        if not PROJECT.fullmatch(project):
            return ()
        params = {"loaders": json.dumps([LOADER]), "include_changelog": "false"}
        data = self.modrinth.get(f"/project/{project}/version", params, allow)
        listed = [version_of(item, project, most) for item in cast(list[Any], data if isinstance(data, list) else [])]
        return tuple(version for version in listed if version is not None)[:VERSIONS_MAX]


# The offers: what view found fetchable, signed, so the packs mode writes only that.


def offer_of_version(hit: Hit, version: PackVersion) -> dict[str, str]:
    """The offer to fetch a version of a modpack."""
    return {
        "project": hit.project,
        "version": version.id,
        "title": hit.title,
        "version_number": version.number,
        "url": version.url,
        "sha512": version.sha512,
        "size": str(version.size),
        "name": version.name,
    }


def message(server: Server, offer: dict[str, str], issued: int) -> bytes:
    """What an offer's signature covers: the server and its instance, the fields, when made."""
    parts = ["modpack-offer", server.id, server.instance, str(issued)]
    return json.dumps(parts + [offer.get(key, "") for key in OFFER_FIELDS]).encode()


def sign(secret: bytes, server: Server, offer: dict[str, str], now: float) -> str:
    """The offer's signature: <issued>.<HMAC-SHA256 hex>."""
    issued = int(now)
    return f"{issued}.{hmac.new(secret, message(server, offer, issued), hashlib.sha256).hexdigest()}"


def offer_valid(secret: bytes, server: Server, form: dict[str, str], now: float, most: int) -> dict[str, str] | None:
    """The offer of a form when its signature is the portal's for this server, at most
    mods.OFFER_SECONDS old, and its fields are as an offer has them (a file at most most bytes);
    else None."""
    offer = {key: form.get(key, "") for key in OFFER_FIELDS}
    signature = form.get("offer", "")
    if not SIGNATURE.fullmatch(signature):
        return None
    issued_text, _, digest = signature.partition(".")
    if not 0 <= now - int(issued_text) <= OFFER_SECONDS:
        return None
    expected = hmac.new(secret, message(server, offer, int(issued_text)), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, digest):
        return None
    found = CDN.fullmatch(offer["url"])
    checks = (
        found is not None and found.group(1) == offer["project"] and found.group(2) == offer["version"],
        SHA512.fullmatch(offer["sha512"]),
        re.fullmatch(r"[1-9][0-9]{0,11}", offer["size"]) and int(offer["size"]) <= most,
        UPLOAD_NAME.fullmatch(offer["name"]),
        title_ok(offer["title"]) and title_ok(offer["version_number"]),
    )
    return offer if all(checks) else None


def request(packs_dir: Path, server: Server, offer: dict[str, str], user: str, now: float) -> None:
    """Writes the fetch request for the host (FETCH.json, 0640, whole and at once, in place of
    an unfinished one) under the folder's lock; PackRefused("fetch_exists") when an upload of the
    name (or anything of the name) is there."""
    content = {"v": 1, "instance": server.instance, "by": user, "at": stamp(now)}
    content |= {key: int(offer[key]) if key == "size" else offer[key] for key in OFFER_FIELDS}
    data = json.dumps(content).encode()
    with locked(packs_dir) as folder:
        with contextlib.suppress(FileNotFoundError):
            os.stat(offer["name"], dir_fd=folder, follow_symlinks=False)
            raise PackRefused("fetch_exists")
        temp = f".{FETCH}.{secrets.token_hex(8)}"
        try:
            write_new(folder, temp, data)
            os.rename(temp, FETCH, src_dir_fd=folder, dst_dir_fd=folder)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(temp, dir_fd=folder)
            raise
        os.fsync(folder)


def read_json(path: Path) -> dict[str, Any]:
    """A small JSON object of the folder, {} without one or for one not as it should be."""
    raw = read_capped(path, FILE_MAX)
    try:
        data: Any = json.loads(raw) if raw is not None else None
    except ValueError, RecursionError:
        return {}
    found = cast(dict[str, Any], data) if isinstance(data, dict) else {}
    return found if found.get("v") == 1 else {}


def pending(packs_dir: Path, server: Server) -> Fetch | None:
    """The fetch the host has not done yet (its FETCH.json of this instance), None without one."""
    data = read_json(packs_dir / FETCH)
    title, number = data.get("title"), data.get("version_number")
    if data.get("instance") != server.instance or not isinstance(title, str) or not isinstance(number, str):
        return None
    if not (title_ok(title) and title_ok(number)):
        return None
    return Fetch(title, number, text(data.get("by"), USER), text(data.get("at"), TIME))


def result(packs_dir: Path) -> Result | None:
    """The host's last fetch (FETCH.result.json), None without one."""
    data = read_json(packs_dir / RESULT)
    outcome, reason, name = data.get("result"), data.get("reason", ""), data.get("name", "")
    if outcome not in ("done", "failed"):
        return None
    reason = reason if outcome == "failed" and reason in REASONS else ""
    name = name if isinstance(name, str) and UPLOAD_NAME.fullmatch(name) else ""
    return Result(str(outcome), str(reason), name, text(data.get("at"), TIME))
