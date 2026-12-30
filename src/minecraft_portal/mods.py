"""A server's extra mods from Modrinth: the list the portal keeps per server (MODS_DIR/<id>/
mods.json, written by the control mode alone under a lock, read by view and by the host), the
offers view signs so control writes only what view found compatible, and view's client of
Modrinth's public API (search, a project's versions), its answers kept a while and its calls
limited.

The host applies the list at the server's next start (itzg/minecraft-server's MODRINTH_PROJECTS,
README.md, File contracts); it builds that value from the ids alone. The list is shown only for a
server whose entry in servers-status names a mod target (servers.ModTarget: its loader and
Minecraft version), and only while the deployment sets MODS_DIR.
"""

from __future__ import annotations

import dataclasses
import hashlib
import hmac
import http.client
import json
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

from . import __version__
from .control import TIME, USER, text
from .imports import stamp
from .packs import PackRefused, locked
from .profiles import NoRedirect
from .security import Limit, Unreadable, read_capped
from .servers import GAME_VERSION, KINDS, LOADERS, PLUGIN_LOADERS, ModTarget, Server

FILE = "mods.json"
FILE_MAX = 256_000
MODS_MAX = 100
# Modrinth's ids (base62, 8 characters) of a project and of a version; a project's slug.
PROJECT = re.compile(r"^[A-Za-z0-9]{8}$")
VERSION_ID = re.compile(r"^[A-Za-z0-9]{8}$")
SLUG = re.compile(r"^[A-Za-z0-9._+-]{1,64}$")
# Whether players need the mod too (Modrinth's client_side; unknown: it did not say).
CLIENT = ("required", "optional", "unsupported", "unknown")
TITLE_MAX = 64
NUMBER_MAX = 64
SUMMARY_MAX = 200
ACTIONS = ("add", "remove", "pin")
# An offer holds as long as a form's token (security.TOKEN_HOURS).
OFFER_SECONDS = 12 * 3600
# Modrinth: an answer at most ANSWER_MAX bytes within CALL_SECONDS; kept KEEP_SECONDS, at most
# KEEP_MAX answers; at most CALLS_PER_MINUTE calls a minute from this process (Modrinth allows 300
# per address); a search page's size, and how far one may page.
ANSWER_MAX = 1_000_000
CALL_SECONDS = 4.0
KEEP_SECONDS = 600.0
KEEP_MAX = 500
CALLS_PER_MINUTE = 120
PAGE = 20
OFFSET_MAX = 1000
QUERY_MAX = 100
VERSIONS_MAX = 50
ICON_PREFIX = "https://cdn.modrinth.com/"
ICON = re.compile(r"^https://cdn\.modrinth\.com/[A-Za-z0-9._~/%-]{1,250}$")
VERSION_TYPES = ("release", "beta", "alpha")
DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})T")
# A version's dependencies on other projects (Modrinth's dependency_type), at most DEPENDENCIES_MAX.
DEPENDENCY_TYPES = ("required", "optional", "incompatible", "embedded")
DEPENDENCIES_MAX = 50
# The loaders Modrinth names on a plugin's versions that Paper runs (Purpur: its own too).
PLUGIN_VERSIONS = ("paper", "spigot", "bukkit")
# The pinned entries a mods page asks Modrinth about at most (a newer version; kept answers free).
UPDATES_MAX = 10
# A page at Modrinth per kind.
PAGES = {"mod": "mod", "datapack": "datapack", "plugin": "plugin"}


def loaders_of(kind: str, target: ModTarget) -> tuple[str, ...]:
    """The loaders a version of this kind must name (any of them) to fit the target."""
    if kind == "datapack":
        return ("datapack",)
    if kind == "plugin":
        return PLUGIN_VERSIONS + (("purpur",) if target.loader == "purpur" else ())
    return (target.loader,)


def loader_of(kind: str, target: ModTarget) -> str:
    """What an entry of this kind keeps as its loader (a pin holds while it matches)."""
    return "datapack" if kind == "datapack" else target.loader


class ModsRefused(PackRefused):
    """A change of the list turned down; the message is a message key (ui.MESSAGES)."""


class ModrinthFailed(Exception):
    """Modrinth gave no usable answer (no network, a timeout, a refusal, its rate limit, ours)."""


def title_ok(value: str) -> bool:
    """Whether a title or a version's number is one the list keeps: printable, no control
    character, 1 to TITLE_MAX characters."""
    return 1 <= len(value) <= TITLE_MAX and value.isprintable() and value == value.strip()


@dataclasses.dataclass(frozen=True)
class Mod:  # pylint: disable=too-many-instance-attributes  # an entry of the list, field by field
    """A mod on a server's list: Modrinth's project (its id, slug and title), the version it is
    pinned to ("": the newest that fits), the loader and Minecraft version it was found for,
    whether players need it too, and who added it when."""

    project: str
    slug: str
    title: str
    version: str = ""
    version_number: str = ""
    loader: str = ""
    minecraft: str = ""
    client: str = "unknown"
    added_by: str = ""
    added: str = ""
    # A mod, a data pack or a plugin (KINDS); an entry without one is a mod.
    kind: str = "mod"

    def outdated(self, target: ModTarget) -> bool:
        """Whether its pin was made for another loader or Minecraft version (the host then takes
        the newest version that fits)."""
        chosen_for = (loader_of(self.kind, target), target.minecraft)
        return bool(self.version) and (self.loader, self.minecraft) != chosen_for

    @property
    def page(self) -> str:
        """Its page at Modrinth."""
        return f"https://modrinth.com/{PAGES[self.kind]}/{self.slug}"

    def as_json(self) -> dict[str, str]:
        """The entry as the file keeps it."""
        return dataclasses.asdict(self)


@dataclasses.dataclass(frozen=True)
class ModList:
    """A server's list: its mods in the order they were added, when it was changed last and by
    whom ("" while there is none)."""

    mods: tuple[Mod, ...] = ()
    updated: str = ""
    by: str = ""

    def get(self, project: str) -> Mod | None:
        """The mod of this project, None when it is not on the list."""
        return next((mod for mod in self.mods if mod.project == project), None)


def entry_of(value: Any) -> Mod | None:
    """An entry of the file, every field checked; None for one that is not as it should be."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    keys = [field.name for field in dataclasses.fields(Mod)]
    if not all(isinstance(fields.get(key, ""), str) for key in keys):
        return None
    mod = Mod(**{key: str(fields.get(key, "")) for key in keys if key != "kind"}, kind=str(fields.get("kind", "mod")))
    checks = (
        PROJECT.fullmatch(mod.project),
        SLUG.fullmatch(mod.slug),
        title_ok(mod.title),
        not mod.version or VERSION_ID.fullmatch(mod.version),
        not mod.version_number or title_ok(mod.version_number),
        mod.loader in ("", *LOADERS, *PLUGIN_LOADERS, "datapack"),
        mod.kind in KINDS,
        not mod.minecraft or GAME_VERSION.fullmatch(mod.minecraft),
        mod.client in CLIENT,
        not mod.added_by or USER.fullmatch(mod.added_by),
        not mod.added or TIME.fullmatch(mod.added),
    )
    return mod if all(checks) else None


def read_version_1(path: Path, limit: int) -> dict[str, Any] | None:
    """A JSON file of this portal's of contract version 1 (None while it is missing); Unreadable
    for one that is not as it should be."""
    raw = read_capped(path, limit)
    try:
        data: Any = None if raw is None else json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise Unreadable(f"{path} is no JSON") from error
    if data is None and raw is None:
        return None
    if not isinstance(data, dict) or cast(dict[str, Any], data).get("v") != 1:
        raise Unreadable(f"{path} is not of version 1")
    return cast(dict[str, Any], data)


def read_mods(folder: Path | None, server: Server) -> ModList:
    """The server's list (none without MODS_DIR, while the file is missing, or for a file of
    another instance: a server made again under the name); Unreadable for a file that is not as it
    should be (it is this portal's own)."""
    if folder is None:
        return ModList()
    path = folder / server.id / FILE
    content = read_version_1(path, FILE_MAX)
    if content is None:
        return ModList()
    if content.get("instance") != server.instance:
        return ModList()
    found: Any = content.get("mods")
    entries = [entry_of(item) for item in cast(list[Any], found if isinstance(found, list) else [None])]
    mods = [entry for entry in entries if entry is not None]
    if len(mods) != len(entries) or len(mods) > MODS_MAX or len({mod.project for mod in mods}) != len(mods):
        raise Unreadable(f"{path} has an entry that is no mod")
    return ModList(tuple(mods), text(content.get("updated"), TIME), text(content.get("by"), USER))


# The offers: what view shows as addable (or a version to pin), signed, so control writes only that.

OFFER_FIELDS = ("project", "slug", "title", "version", "version_number", "client", "kind")


# An offer's signature: when it was made (seconds) and the HMAC-SHA256's hex digits.
SIGNATURE = re.compile(r"^[0-9]{1,12}\.[0-9a-f]{64}$")


def offer_message(server: Server, target: ModTarget, offer: dict[str, str], issued: int) -> bytes:
    """What an offer's signature covers: the server's instance and mod target, the mod's fields
    and when it was made."""
    parts = ["mod-offer", server.id, server.instance, target.loader, target.minecraft, str(issued)]
    return json.dumps(parts + [offer.get(key, "") for key in OFFER_FIELDS]).encode()


def signed(secret: bytes, message: Callable[[int], bytes], now: float) -> str:
    """A signature of what message gives for the time: <issued>.<HMAC-SHA256 hex>."""
    issued = int(now)
    return f"{issued}.{hmac.new(secret, message(issued), hashlib.sha256).hexdigest()}"


def signature_ok(secret: bytes, message: Callable[[int], bytes], signature: str, now: float) -> bool:
    """Whether a signature is signed's for what message gives, at most OFFER_SECONDS old."""
    if not SIGNATURE.fullmatch(signature):
        return False
    issued_text, _, digest = signature.partition(".")
    issued = int(issued_text)
    if not 0 <= now - issued <= OFFER_SECONDS:
        return False
    return hmac.compare_digest(hmac.new(secret, message(issued), hashlib.sha256).hexdigest(), digest)


def sign_offer(secret: bytes, server: Server, target: ModTarget, offer: dict[str, str], now: float) -> str:
    """The offer's signature: <issued>.<HMAC-SHA256 hex>."""
    return signed(secret, lambda issued: offer_message(server, target, offer, issued), now)


# pylint: disable-next=too-many-arguments,too-many-positional-arguments  # what an offer is checked against
def offer_valid(
    secret: bytes, server: Server, target: ModTarget, offer: dict[str, str], signature: str, now: float
) -> bool:
    """Whether the signature is the portal's for this offer, server and mod target, at most
    OFFER_SECONDS old."""
    return signature_ok(secret, lambda issued: offer_message(server, target, offer, issued), signature, now)


def offer_of(form: dict[str, str]) -> dict[str, str]:
    """An offer's fields from a form, each checked; ModsRefused("mod_invalid") for one that is
    not as an offer has it."""
    offer = {key: form.get(key, "") for key in OFFER_FIELDS}
    checks = (
        offer["kind"] in KINDS,
        PROJECT.fullmatch(offer["project"]),
        SLUG.fullmatch(offer["slug"]),
        title_ok(offer["title"]),
        not offer["version"] or VERSION_ID.fullmatch(offer["version"]),
        not offer["version_number"] or title_ok(offer["version_number"]),
        bool(offer["version"]) == bool(offer["version_number"]),
        offer["client"] in CLIENT,
    )
    if not all(checks):
        raise ModsRefused("mod_invalid")
    return offer


# pylint: disable-next=too-many-arguments  # a change's parts
def change(
    folder: Path, server: Server, target: ModTarget, *, user: str, action: str, offer: dict[str, str], now: float
) -> str:
    """Changes the server's list under the folder's lock and returns the message key: add the
    offered mod (not on it yet, fewer than MODS_MAX, of a kind the target takes), remove it, or pin
    it to the offered version ("": the newest that fits). ModsRefused for a change that cannot be
    made."""
    if action not in ACTIONS or (action != "remove" and offer.get("kind") not in target.kinds):
        raise ModsRefused("mod_invalid")
    own = folder / server.id
    with locked(own):
        current = read_mods(folder, server)
        mods = list(current.mods)
        found = current.get(offer["project"])
        if action == "add":
            if found is not None:
                raise ModsRefused("mod_present")
            if len(mods) >= MODS_MAX:
                raise ModsRefused("mod_limit")
            mods.append(
                Mod(
                    project=offer["project"],
                    slug=offer["slug"],
                    title=offer["title"],
                    version=offer["version"],
                    version_number=offer["version_number"],
                    loader=loader_of(offer["kind"], target),
                    minecraft=target.minecraft,
                    client=offer["client"],
                    added_by=user,
                    added=stamp(now),
                    kind=offer["kind"],
                )
            )
        elif found is None:
            raise ModsRefused("mod_unknown")
        elif action == "remove":
            mods.remove(found)
        elif found.kind != offer["kind"]:
            raise ModsRefused("mod_invalid")
        else:
            # The offer's title, slug and client side too: Modrinth's as of now.
            pinned = dataclasses.replace(
                found,
                slug=offer["slug"],
                title=offer["title"],
                client=offer["client"],
                version=offer["version"],
                version_number=offer["version_number"],
                loader=loader_of(found.kind, target),
                minecraft=target.minecraft,
            )
            mods[mods.index(found)] = pinned
        content = {
            "v": 1,
            "instance": server.instance,
            "updated": stamp(now),
            "by": user,
            "mods": [mod.as_json() for mod in mods],
        }
        write(own / FILE, json.dumps(content, indent=1))
    return {"add": "mod_added", "remove": "mod_removed", "pin": "mod_pinned"}[action]


def write(path: Path, content: str) -> None:
    """The file written beside it and renamed into place (0640), so a reader sees it whole."""
    if len(content.encode()) > FILE_MAX:
        raise ModsRefused("mod_limit")
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as new:
            new.write(content)
            new.flush()
            os.fsync(new.fileno())
        os.chmod(name, 0o640)
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise


# Modrinth.


@dataclasses.dataclass(frozen=True)
class Hit:  # pylint: disable=too-many-instance-attributes  # a search result, field by field
    """A project as a search finds it: its id, slug, title, summary, icon ("" none), downloads,
    and whether players need it too."""

    project: str
    slug: str
    title: str
    summary: str
    icon: str
    downloads: int
    client: str

    def offer(self, version: str = "", number: str = "", kind: str = "mod") -> dict[str, str]:
        """The offer to add it as a kind of KINDS (or pin it to a version)."""
        return {
            "kind": kind,
            "project": self.project,
            "slug": self.slug,
            "title": self.title,
            "version": version,
            "version_number": number,
            "client": self.client,
        }


@dataclasses.dataclass(frozen=True)
class Version:
    """A project's version that fits the server: its id, number, type, the day it came out, and
    the projects it depends on (project id, DEPENDENCY_TYPES), as Modrinth lists them."""

    id: str
    number: str
    type: str
    published: str
    dependencies: tuple[tuple[str, str], ...] = ()


@dataclasses.dataclass(frozen=True)
class Dependency:
    """A project a version depends on, as the mod's page shows it: its id, how (DEPENDENCY_TYPES
    but embedded), its title and slug ("" when Modrinth did not name it), whether it is on
    the server's list and whether it comes with the modpack the server runs (in_pack)."""

    project: str
    type: str
    title: str = ""
    slug: str = ""
    listed: bool = False
    in_pack: bool = False


@dataclasses.dataclass(frozen=True)
class SearchPage:
    """A page of search results and how many there are in all."""

    hits: tuple[Hit, ...] = ()
    total: int = 0
    offset: int = 0


Fetch = Callable[[str, dict[str, str]], tuple[int, dict[str, str], bytes]]
OPENER = urllib.request.build_opener(NoRedirect())


def fetch(url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
    """A GET of Modrinth's API (no redirect; HTTPS_PROXY as the environment names it): the status,
    the headers (names in lower case) and at most ANSWER_MAX + 1 bytes of the body;
    ModrinthFailed when there is no answer."""
    try:
        with OPENER.open(urllib.request.Request(url, headers=headers), timeout=CALL_SECONDS) as answer:
            found = {key.lower(): value for key, value in answer.headers.items()}
            return answer.status, found, answer.read(ANSWER_MAX + 1)
    except urllib.error.HTTPError as error:
        found = {key.lower(): value for key, value in error.headers.items()} if error.headers else {}
        return error.code, found, b""
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise ModrinthFailed(f"Modrinth cannot be reached: {type(error).__name__}") from error


def client_of(value: Any) -> str:
    """Whether players need a project, by its client_side."""
    return value if value in ("required", "optional", "unsupported") else "unknown"


def hit_of(value: Any, on_server: bool = True) -> Hit | None:
    """A search result or project, every field checked; None for one not usable here (no valid
    id, slug or title; or, on_server, a mod servers cannot run: server_side unsupported; a
    resource pack's is, as only players' games load it)."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    project = fields.get("project_id", fields.get("id"))
    slug, title = fields.get("slug"), fields.get("title")
    if not (isinstance(project, str) and PROJECT.fullmatch(project) and isinstance(slug, str) and SLUG.fullmatch(slug)):
        return None
    if not isinstance(title, str) or (on_server and fields.get("server_side") == "unsupported"):
        return None
    title = " ".join(title.split())[:TITLE_MAX].strip()
    summary = fields.get("description")
    icon = fields.get("icon_url")
    downloads = fields.get("downloads")
    if not title_ok(title):
        return None
    return Hit(
        project=project,
        slug=slug,
        title=title,
        summary=" ".join(summary.split())[:SUMMARY_MAX] if isinstance(summary, str) and summary.isprintable() else "",
        icon=icon if isinstance(icon, str) and ICON.fullmatch(icon) else "",
        downloads=downloads if isinstance(downloads, int) and not isinstance(downloads, bool) and downloads >= 0 else 0,
        client=client_of(fields.get("client_side")),
    )


def dependencies_of(value: Any) -> tuple[tuple[str, str], ...]:
    """A version's dependencies on projects (those by a project id, each once), at most
    DEPENDENCIES_MAX."""
    found: dict[str, str] = {}
    for item in cast(list[Any], value if isinstance(value, list) else []):
        if not isinstance(item, dict):
            continue
        fields = cast(dict[str, Any], item)
        project, kind = fields.get("project_id"), fields.get("dependency_type")
        if isinstance(project, str) and PROJECT.fullmatch(project) and kind in DEPENDENCY_TYPES:
            found.setdefault(project, str(kind))
    return tuple(found.items())[:DEPENDENCIES_MAX]


def version_base(value: Any, loaders: tuple[str, ...]) -> tuple[Version, dict[str, Any]] | None:
    """A version whose loaders name one of these, its id, number, type, day and dependencies
    checked, with its fields for the caller's other checks; None for another."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    version_id, number, release = fields.get("id"), fields.get("version_number"), fields.get("version_type")
    named: Any = fields.get("loaders")
    if not (isinstance(version_id, str) and VERSION_ID.fullmatch(version_id) and isinstance(number, str)):
        return None
    if not (isinstance(named, list) and any(loader in named for loader in loaders)):
        return None
    number = " ".join(number.split())[:NUMBER_MAX].strip()
    if not title_ok(number):
        return None
    published = fields.get("date_published")
    day = DATE.match(published) if isinstance(published, str) else None
    version = Version(
        version_id,
        number,
        release if release in VERSION_TYPES else "release",
        day.group(1) if day else "",
        dependencies_of(fields.get("dependencies")),
    )
    return version, fields


def version_of(value: Any, target: ModTarget, kind: str = "mod") -> Version | None:
    """A version of a kind that fits the target (its loaders name one of loaders_of, its game
    versions the server's), every field checked; None for another."""
    found = version_base(value, loaders_of(kind, target))
    if found is None:
        return None
    games: Any = found[1].get("game_versions")
    return found[0] if isinstance(games, list) and target.minecraft in games else None


def page_of(data: Any, offset: int, on_server: bool = True) -> SearchPage:
    """A search's answer as a page (the projects a server runs, on_server as hit_of's, every field
    checked); ModrinthFailed for no answer."""
    if not isinstance(data, dict):
        raise ModrinthFailed("no search answer")
    content = cast(dict[str, Any], data)
    found: Any = content.get("hits")
    hits = [hit_of(item, on_server) for item in cast(list[Any], found if isinstance(found, list) else [])]
    total = content.get("total_hits")
    return SearchPage(
        tuple(hit for hit in hits if hit is not None),
        total if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else 0,
        max(0, min(offset, OFFSET_MAX)),
    )


def newest(versions: tuple[Version, ...]) -> Version | None:
    """The version a pin could move to: the newest release, else the newest of any type."""
    return next((version for version in versions if version.type == "release"), versions[0] if versions else None)


class Modrinth:  # pylint: disable=too-many-instance-attributes  # its settings, cache and limits
    """Modrinth's public API as view uses it: each answer kept KEEP_SECONDS, at most
    CALLS_PER_MINUTE calls a minute, none while Modrinth says its limit is reached."""

    def __init__(
        self, api: str, contact: str = "", fetcher: Fetch = fetch, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.api = api.rstrip("/")
        agent = f"minecraft-portal/{__version__}"
        self.headers = {"Accept": "application/json", "User-Agent": f"{agent} ({contact})" if contact else agent}
        self.fetcher = fetcher
        self.clock = clock
        self.kept: dict[str, tuple[float, Any]] = {}
        self.lock = threading.Lock()
        self.limit = Limit(CALLS_PER_MINUTE, 60.0)
        self.paused_until = 0.0

    def url(self, path: str, query: dict[str, str]) -> str:
        """A GET's address."""
        return f"{self.api}{path}?{urllib.parse.urlencode(query)}" if query else f"{self.api}{path}"

    def kept_answer(self, path: str, query: dict[str, str]) -> bool:
        """Whether a GET's answer is kept (no call needed)."""
        kept = self.kept.get(self.url(path, query))
        return kept is not None and self.clock() < kept[0]

    def get(self, path: str, query: dict[str, str], allow: Callable[[], bool] | None = None) -> Any:
        """The JSON of a GET of the API (kept, else asked); ModrinthFailed without one;
        ModrinthLimited when a call is needed and allow (the person's limit, counted only then)
        says no."""
        url = self.url(path, query)
        now = self.clock()
        with self.lock:
            kept = self.kept.get(url)
            if kept is not None and now < kept[0]:
                return kept[1]
            # Modrinth's pause first: a call that would not be made costs the person nothing.
            if now < self.paused_until:
                raise ModrinthFailed("rate limited")
        if allow is not None and not allow():
            raise ModrinthLimited("the person's searches")
        with self.lock:
            if not self.limit.allow("modrinth", now):
                raise ModrinthFailed("rate limited")
        status, headers, body = self.fetcher(url, self.headers)
        if status == 429 or headers.get("x-ratelimit-remaining") == "0":
            wait = headers.get("retry-after") or headers.get("x-ratelimit-reset") or "60"
            seconds = min(int(wait), 300) if re.fullmatch(r"[0-9]{1,6}", wait) else 60
            with self.lock:
                # Never shortened by a later answer of a call made before.
                self.paused_until = max(self.paused_until, self.clock() + seconds)
        if status == 404:
            data: Any = None
        elif status != 200 or len(body) > ANSWER_MAX:
            raise ModrinthFailed(f"Modrinth answered {status}")
        else:
            try:
                data = json.loads(body)
            except (ValueError, RecursionError) as error:
                raise ModrinthFailed("Modrinth's answer is no JSON") from error
        with self.lock:
            self.kept.pop(url, None)
            while len(self.kept) >= KEEP_MAX:
                self.kept.pop(next(iter(self.kept)))
            self.kept[url] = (self.clock() + KEEP_SECONDS, data)
        return data

    def search_kept(self, query: str, target: ModTarget, offset: int = 0, kind: str = "mod") -> bool:
        """Whether a search's answer is kept (search answers at once)."""
        return self.kept_answer("/search", search_params(query, target, offset, kind))

    # pylint: disable-next=too-many-arguments,too-many-positional-arguments  # a search's parts
    def search(
        self,
        query: str,
        target: ModTarget,
        offset: int = 0,
        allow: Callable[[], bool] | None = None,
        kind: str = "mod",
    ) -> SearchPage:
        """A page of projects of a kind that fit the target and run on a server: by relevance to
        the query, the most downloaded without one (allow: as get's)."""
        return page_of(self.get("/search", search_params(query, target, offset, kind), allow), offset)

    def project(self, project: str, allow: Callable[[], bool] | None = None, kind: str = "mod") -> Hit | None:
        """A project by its id (None when Modrinth has none, or it is none of Modrinth's project
        type kind, "mod" for data packs and plugins too, that a server runs)."""
        if not PROJECT.fullmatch(project):
            return None
        data = self.get(f"/project/{project}", {}, allow)
        if not isinstance(data, dict) or cast(dict[str, Any], data).get("project_type") != kind:
            return None
        return hit_of(data)

    def versions(
        self, project: str, target: ModTarget, allow: Callable[[], bool] | None = None, kind: str = "mod"
    ) -> tuple[Version, ...]:
        """The project's versions of a kind that fit the target, the newest first (at most
        VERSIONS_MAX)."""
        if not PROJECT.fullmatch(project):
            return ()
        params = {
            "loaders": json.dumps(list(loaders_of(kind, target))),
            "game_versions": json.dumps([target.minecraft]),
            "include_changelog": "false",
        }
        data = self.get(f"/project/{project}/version", params, allow)
        listed = [version_of(item, target, kind) for item in cast(list[Any], data if isinstance(data, list) else [])]
        return tuple(version for version in listed if version is not None)[:VERSIONS_MAX]

    def versions_kept(self, project: str, target: ModTarget, kind: str = "mod") -> bool:
        """Whether a project's versions are kept (versions answers at once)."""
        params = {
            "loaders": json.dumps(list(loaders_of(kind, target))),
            "game_versions": json.dumps([target.minecraft]),
            "include_changelog": "false",
        }
        return self.kept_answer(f"/project/{project}/version", params)

    def names(self, projects: tuple[str, ...], allow: Callable[[], bool] | None = None) -> dict[str, tuple[str, str]]:
        """The slug and title of each project Modrinth knows (one call for all; at most
        DEPENDENCIES_MAX ids), by its id."""
        ids = [project for project in projects if PROJECT.fullmatch(project)][:DEPENDENCIES_MAX]
        if not ids:
            return {}
        data = self.get("/projects", {"ids": json.dumps(ids, separators=(",", ":"))}, allow)
        found: dict[str, tuple[str, str]] = {}
        for item in cast(list[Any], data if isinstance(data, list) else []):
            fields = cast(dict[str, Any], item) if isinstance(item, dict) else {}
            project, slug, title = fields.get("id"), fields.get("slug"), fields.get("title")
            if project in ids and isinstance(slug, str) and SLUG.fullmatch(slug) and isinstance(title, str):
                title = " ".join(title.split())[:TITLE_MAX].strip()
                if title_ok(title):
                    found[str(project)] = (slug, title)
        return found


class ModrinthLimited(ModrinthFailed):
    """A call refused by the person's own limit (not Modrinth's)."""


def query_params(query: str, facets: list[list[str]], offset: int) -> dict[str, str]:
    """A search's query: the facets, by relevance to the query, the most downloaded without one."""
    return {
        "query": query[:QUERY_MAX],
        "facets": json.dumps(facets, separators=(",", ":")),
        "index": "relevance" if query else "downloads",
        "limit": str(PAGE),
        "offset": str(max(0, min(offset, OFFSET_MAX))),
    }


def search_params(query: str, target: ModTarget, offset: int, kind: str = "mod") -> dict[str, str]:
    """A search's query: the projects of a kind (mods for the loader, data packs, plugins) that
    fit the target and run on a server, by relevance to the query, the most downloaded without
    one."""
    facets = [
        [f"project_type:{kind}"],
        [f"categories:{loader}" for loader in loaders_of(kind, target)],
        [f"versions:{target.minecraft}"],
        ["server_side:required", "server_side:optional"],
    ]
    return query_params(query, facets, offset)
