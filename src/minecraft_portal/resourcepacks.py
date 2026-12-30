"""A server's resource pack from Modrinth: the one pack its managers chose (MODS_DIR/<id>/
resourcepack.json, written by the control mode alone under the mods folder's lock, read by view
and by the host), the offers view signs so control writes only a file view found at Modrinth with
its CDN address and SHA-1, and the calls of Modrinth's public API for resource packs (search, a
project, its versions with their files) through mods.Modrinth's kept answers and limits.

The host checks the file again, downloads it once from Modrinth's CDN to verify its SHA-1, and
then has the server offer it to every player who joins (server.properties' resource-pack,
resource-pack-sha1, resource-pack-id, require-resource-pack, resource-pack-prompt) from its next
start (README.md, File contracts). The page offers the choice only while servers-status says
resource_packs.
"""

from __future__ import annotations

import dataclasses
import json
import re
import urllib.parse
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

from .control import TIME, USER, Status, text
from .imports import stamp
from .progress import stamp_time
from . import mods
from .mods import (
    DATE,
    PROJECT,
    SLUG,
    TITLE_MAX,
    VERSION_ID,
    VERSION_TYPES,
    VERSIONS_MAX,
    Hit,
    Modrinth,
    ModsRefused,
    SearchPage,
    hit_of,
    page_of,
    query_params,
    read_version_1,
    signature_ok,
    signed,
    title_ok,
    write,
)
from .packs import locked
from .progress import ResourcePackReport
from .security import Unreadable
from .servers import GAME_VERSION, Server

FILE = "resourcepack.json"
FILE_MAX = 16_000
# Minecraft's own limit for a server resource pack (250 MiB): a larger one the game refuses.
SIZE_MAX = 262_144_000
PROMPT_MAX = 160
PROMPT_UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\\]")
# A file name's percent escapes: well formed, none of a separator, a dot or a control character.
ESCAPE = re.compile(r"%(?![0-9A-Fa-f]{2})|%(?:2[EeFf]|5[Cc]|[01][0-9A-Fa-f]|7[Ff])")
SHA1 = re.compile(r"^[0-9a-f]{40}$")
# A version's file at Modrinth's CDN: its project's and version's folder, a .zip.
CDN = re.compile(
    r"^https://cdn\.modrinth\.com/data/(?P<project>[A-Za-z0-9]{8})/versions/(?P<version>[A-Za-z0-9]{8})/"
    r"[A-Za-z0-9._~%+()!-]{1,200}$"
)
URL_MAX = 400
OFFER_FIELDS = ("project", "slug", "title", "version", "version_number", "url", "sha1", "size")
# An offer holds as long as a form's token (security.TOKEN_HOURS), as mods' offers.
OFFER_SECONDS = 12 * 3600


def cdn_ok(url: str, project: str, version: str) -> bool:
    """Whether an address is a .zip at Modrinth's CDN in this project's and version's folder."""
    match = CDN.fullmatch(url) if len(url) <= URL_MAX else None
    return (
        match is not None
        and (match.group("project"), match.group("version")) == (project, version)
        and url.lower().endswith(".zip")
        and not ESCAPE.search(url)
    )


def prompt_ok(value: str) -> bool:
    """Whether a prompt may be sent: at most PROMPT_MAX printable characters, no control
    character, no backslash ("" for none)."""
    return (
        len(value) <= PROMPT_MAX and not PROMPT_UNSAFE.search(value) and value.isprintable() and value == value.strip()
    )


@dataclasses.dataclass(frozen=True)
class Pack:  # pylint: disable=too-many-instance-attributes  # the file's pack, field by field
    """The chosen pack: Modrinth's project (id, slug, title), its version (id, number) and the
    Minecraft version it was chosen for, its file at the CDN (address, SHA-1, size), whether
    players must accept it and the prompt they see, who chose it when."""

    project: str
    slug: str
    title: str
    version: str
    version_number: str
    minecraft: str
    url: str
    sha1: str
    size: int
    required: bool = False
    prompt: str = ""
    chosen_by: str = ""
    chosen: str = ""

    @property
    def page(self) -> str:
        """Its page at Modrinth."""
        return f"https://modrinth.com/resourcepack/{self.slug}"

    def outdated(self, minecraft: str) -> bool:
        """Whether it was chosen for another Minecraft version than the server's now."""
        return bool(minecraft) and self.minecraft != minecraft

    def as_json(self) -> dict[str, Any]:
        """The pack as the file keeps it."""
        return dataclasses.asdict(self)


@dataclasses.dataclass(frozen=True)
class Choice:
    """A server's file: its pack (None: none chosen, or removed), when it changed last and by
    whom ("" while there is no file)."""

    pack: Pack | None = None
    updated: str = ""
    by: str = ""


def pack_of(value: Any) -> Pack | None:
    """The file's pack, every field checked; None for one that is not as it should be."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    strings = [field.name for field in dataclasses.fields(Pack) if field.name not in ("size", "required")]
    size, required = fields.get("size"), fields.get("required", False)
    if not all(isinstance(fields.get(key, ""), str) for key in strings):
        return None
    if not isinstance(size, int) or isinstance(size, bool) or not isinstance(required, bool):
        return None
    pack = Pack(**{key: str(fields.get(key, "")) for key in strings}, size=size, required=required)
    checks = (
        PROJECT.fullmatch(pack.project),
        SLUG.fullmatch(pack.slug),
        title_ok(pack.title),
        VERSION_ID.fullmatch(pack.version),
        title_ok(pack.version_number),
        GAME_VERSION.fullmatch(pack.minecraft),
        cdn_ok(pack.url, pack.project, pack.version),
        SHA1.fullmatch(pack.sha1),
        0 < pack.size <= SIZE_MAX,
        prompt_ok(pack.prompt),
        not pack.chosen_by or USER.fullmatch(pack.chosen_by),
        not pack.chosen or TIME.fullmatch(pack.chosen),
    )
    return pack if all(checks) else None


def read_choice(folder: Path | None, server: Server) -> Choice:
    """The server's file (none without MODS_DIR, while it is missing, or for a file of another
    instance: a server made again under the name); Unreadable for one that is not as it should be
    (it is this portal's own)."""
    if folder is None:
        return Choice()
    path = folder / server.id / FILE
    content = read_version_1(path, FILE_MAX)
    if content is None:
        return Choice()
    if content.get("instance") != server.instance:
        return Choice()
    found = content.get("pack")
    pack = pack_of(found)
    if found is not None and pack is None:
        raise Unreadable(f"{path} holds a pack that is not one")
    return Choice(pack, text(content.get("updated"), TIME), text(content.get("by"), USER))


# The offers: the versions view shows as choosable, signed, so control writes only those.


def offer_message(server: Server, minecraft: str, offer: dict[str, str], issued: int) -> bytes:
    """What an offer's signature covers: the server's instance and Minecraft version, the pack's
    fields and when it was made."""
    parts = ["resourcepack-offer", server.id, server.instance, minecraft, str(issued)]
    return json.dumps(parts + [offer.get(key, "") for key in OFFER_FIELDS]).encode()


def sign_offer(secret: bytes, server: Server, minecraft: str, offer: dict[str, str], now: float) -> str:
    """The offer's signature: <issued>.<HMAC-SHA256 hex>."""
    return signed(secret, lambda issued: offer_message(server, minecraft, offer, issued), now)


# pylint: disable-next=too-many-arguments,too-many-positional-arguments  # what an offer is checked against
def offer_valid(
    secret: bytes, server: Server, minecraft: str, offer: dict[str, str], signature: str, now: float
) -> bool:
    """Whether the signature is the portal's for this offer, server and Minecraft version, at
    most OFFER_SECONDS old."""
    return signature_ok(secret, lambda issued: offer_message(server, minecraft, offer, issued), signature, now)


def offer_of(form: dict[str, str]) -> dict[str, str]:
    """An offer's fields from a form, each checked; ModsRefused("pack_invalid") for one that is
    not as an offer has it."""
    offer = {key: form.get(key, "") for key in OFFER_FIELDS}
    checks = (
        PROJECT.fullmatch(offer["project"]),
        SLUG.fullmatch(offer["slug"]),
        title_ok(offer["title"]),
        VERSION_ID.fullmatch(offer["version"]),
        title_ok(offer["version_number"]),
        cdn_ok(offer["url"], offer["project"], offer["version"]),
        SHA1.fullmatch(offer["sha1"]),
        re.fullmatch(r"[1-9][0-9]{0,8}", offer["size"]) and int(offer["size"]) <= SIZE_MAX,
    )
    if not all(checks):
        raise ModsRefused("pack_invalid")
    return offer


# pylint: disable-next=too-many-arguments  # a change's parts
def change(  # pylint: disable=too-many-arguments  # the change, field by field
    folder: Path,
    server: Server,
    minecraft: str,
    *,
    user: str,
    action: str,
    offer: dict[str, str] | None = None,
    required: bool = False,
    prompt: str = "",
    now: float,
) -> str:
    """One change of the chosen pack, read and written under the mods folder's lock (a change made
    meanwhile is never undone): pack_choose the offered pack (keeping whether players must accept
    it and their prompt), pack_options those two (keeping who chose it and when), pack_remove the
    chosen one. Returns the message key; ModsRefused for one that cannot be made (a prompt that may
    not be sent, nothing chosen to change). Each write gets a later updated than the one before,
    so the host's report about one never reads as about another."""
    if not prompt_ok(prompt):
        raise ModsRefused("pack_prompt")
    own = folder / server.id
    with locked(own):
        current = read_choice(folder, server)
        old = current.pack
        if action != "pack_choose" and old is None:
            raise ModsRefused("pack_none")
        pack: Pack | None = None
        if action == "pack_choose" and offer is not None:
            pack = Pack(
                **{key: offer[key] for key in OFFER_FIELDS if key != "size"},
                minecraft=minecraft,
                size=int(offer["size"]),
                required=old.required if old is not None else False,
                prompt=old.prompt if old is not None else "",
                chosen_by=user,
                chosen=stamp(now),
            )
        elif action == "pack_options" and old is not None:
            pack = dataclasses.replace(old, required=required, prompt=prompt)
        elif action != "pack_remove":
            raise ModsRefused("pack_invalid")
        updated = now if not current.updated else max(now, stamp_time(current.updated) + 1)
        content = {
            "v": 1,
            "instance": server.instance,
            "updated": stamp(updated),
            "by": user,
            "pack": pack.as_json() if pack is not None else None,
        }
        write(own / FILE, json.dumps(content, indent=1))
    if action == "pack_remove":
        return "pack_removed"
    if action == "pack_options":
        return "pack_saved"
    return "pack_changed" if old is not None and pack is not None and old.project == pack.project else "pack_chosen"


# Modrinth's resource packs.


@dataclasses.dataclass(frozen=True, kw_only=True)
class Version(mods.Version):
    """A pack's version for the server's Minecraft version (as a mod's, no dependencies) with its
    file at the CDN: the file's address, SHA-1, size and name."""

    url: str
    sha1: str
    size: int
    name: str

    @property
    def too_big(self) -> bool:
        """Whether Minecraft would refuse its file (larger than SIZE_MAX)."""
        return self.size > SIZE_MAX

    def offer(self, hit: Hit) -> dict[str, str]:
        """The offer to choose this version of the pack."""
        return {
            "project": hit.project,
            "slug": hit.slug,
            "title": hit.title,
            "version": self.id,
            "version_number": self.number,
            "url": self.url,
            "sha1": self.sha1,
            "size": str(self.size),
        }


def file_of(fields: dict[str, Any], project: str, version: str) -> tuple[str, str, int, str] | None:
    """A version's file (its primary one, else its only one): address, SHA-1, size and name,
    each checked (a .zip at Modrinth's CDN in the version's folder); None without one."""
    found: Any = fields.get("files")
    items = cast(list[Any], found if isinstance(found, list) else [])
    files = [cast(dict[str, Any], item) for item in items if isinstance(item, dict)]
    chosen = next((item for item in files if item.get("primary") is True), files[0] if len(files) == 1 else None)
    if chosen is None:
        return None
    url, size, name, hashes = chosen.get("url"), chosen.get("size"), chosen.get("filename"), chosen.get("hashes")
    sha1 = cast(dict[str, Any], hashes).get("sha1") if isinstance(hashes, dict) else None
    if not (isinstance(url, str) and cdn_ok(url, project, version)):
        return None
    if not (isinstance(sha1, str) and SHA1.fullmatch(sha1)):
        return None
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        return None
    shown = name if isinstance(name, str) and name.isprintable() else urllib.parse.unquote(url.rsplit("/", 1)[1])
    return url, sha1, size, " ".join(shown.split())[:TITLE_MAX]


def version_of(value: Any, project: str, minecraft: str) -> Version | None:
    """A version of a resource pack for this Minecraft version with a file Minecraft can take,
    every field checked; None for another."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    version_id, number, release = fields.get("id"), fields.get("version_number"), fields.get("version_type")
    games: Any = fields.get("game_versions")
    if not (isinstance(version_id, str) and VERSION_ID.fullmatch(version_id) and isinstance(number, str)):
        return None
    if not (isinstance(games, list) and minecraft in games) or fields.get("project_id", project) != project:
        return None
    number = " ".join(number.split())[:TITLE_MAX].strip()
    found = file_of(fields, project, version_id)
    if not title_ok(number) or found is None:
        return None
    published = fields.get("date_published")
    day = DATE.match(published) if isinstance(published, str) else None
    url, sha1, size, name = found
    return Version(
        id=version_id,
        number=number,
        type=release if release in VERSION_TYPES else "release",
        published=day.group(1) if day else "",
        url=url,
        sha1=sha1,
        size=size,
        name=name,
    )


def search_params(query: str, minecraft: str, offset: int) -> dict[str, str]:
    """A search's query: the resource packs for the Minecraft version, by relevance to the query,
    the most downloaded without one."""
    return query_params(query, [["project_type:resourcepack"], [f"versions:{minecraft}"]], offset)


def search_kept(modrinth: Modrinth, query: str, minecraft: str, offset: int = 0) -> bool:
    """Whether a search's answer is kept (the page shows its results at once)."""
    return modrinth.kept_answer("/search", search_params(query, minecraft, offset))


def search(
    modrinth: Modrinth, query: str, minecraft: str, offset: int = 0, allow: Callable[[], bool] | None = None
) -> SearchPage:
    """A page of resource packs for the Minecraft version (allow: as Modrinth.get's)."""
    return page_of(modrinth.get("/search", search_params(query, minecraft, offset), allow), offset, on_server=False)


def find_project(modrinth: Modrinth, project_id: str, allow: Callable[[], bool] | None = None) -> Hit | None:
    """A resource pack by its id (None when Modrinth has none, or it is no resource pack)."""
    if not PROJECT.fullmatch(project_id):
        return None
    data = modrinth.get(f"/project/{project_id}", {}, allow)
    if not isinstance(data, dict) or cast(dict[str, Any], data).get("project_type") != "resourcepack":
        return None
    return hit_of(data, on_server=False)


def versions_params(minecraft: str) -> dict[str, str]:
    """A pack's versions' query: those for the Minecraft version."""
    return {
        "loaders": json.dumps(["minecraft"]),
        "game_versions": json.dumps([minecraft]),
        "include_changelog": "false",
    }


def versions(
    modrinth: Modrinth, project_id: str, minecraft: str, allow: Callable[[], bool] | None = None
) -> tuple[Version, ...]:
    """The pack's versions for the Minecraft version, the newest first (at most VERSIONS_MAX)."""
    if not PROJECT.fullmatch(project_id):
        return ()
    data = modrinth.get(f"/project/{project_id}/version", versions_params(minecraft), allow)
    listed = [
        version_of(item, project_id, minecraft) for item in cast(list[Any], data if isinstance(data, list) else [])
    ]
    return tuple(version for version in listed if version is not None)[:VERSIONS_MAX]


def state_of(choice: Choice, report: ResourcePackReport | None) -> str:
    """Where the file stands for the page: "" without a file; "pending" while the host has not
    looked at this one (no report, or one about another file); else the report's state."""
    if not choice.updated:
        return ""
    if report is None or report.updated != choice.updated:
        return "pending"
    return report.state


@dataclasses.dataclass(frozen=True)
class Offered:
    """The resource pack the server offers players now: its address, whether they must accept
    it, and its title and page when it is the one chosen here ("": the server's own, from its
    modpack or an address set by hand)."""

    url: str
    required: bool
    title: str = ""
    page: str = ""


def offered(choice: Choice, status: Status) -> Offered | None:
    """What the server offers players now: its own server.properties as the host read it (the
    truth), else the pack chosen here once the host says the server started with it; None for
    none or not known."""
    pack = choice.pack
    if status.properties is not None:
        url = status.properties.get("resource_pack", "")
        if not url:
            return None
        required = status.properties.get("require_resource_pack") == "true"
        if pack is not None and pack.url == url:
            return Offered(url, required, pack.title, pack.page)
        return Offered(url, required)
    report = status.resource_pack
    if pack is not None and report is not None and report.updated == choice.updated and report.state == "applied":
        return Offered(pack.url, pack.required, pack.title, pack.page)
    return None
