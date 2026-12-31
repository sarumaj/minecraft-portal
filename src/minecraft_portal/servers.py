"""The servers the portal shows and who may do what on each: the host's servers-status
(SERVERS_STATUS_FILE, the servers job's, read only) and the host's people.json (PEOPLE_FILE,
read only), both read on every request.

A server's pages and forms name it by its id (a folder of that name in every per-function
folder) and its instance (the one creation it is): a form for a server deleted and made again
under the same name is refused (stale_instance). Nothing here is trusted beyond its checks: every
field is matched, anything else left out.
"""

from __future__ import annotations

import dataclasses
import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

from .control import TIME, USER, names, parse_time, section, text
from .progress import Progress, read_progress
from .security import Unreadable, read_capped

# The contracts' version this release reads (README.md, File contracts): another one is a host
# (or role) newer or older than the portal, answered 503 "update pending" until both match.
VERSION = 1
# A server id as the control contract has it (the host makes them stricter: 3 to 20 characters).
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
INSTANCE = re.compile(r"^[0-9a-f]{32}$")
STATES = ("creating", "active", "deleting", "failed")
TIERS = re.compile(r"^[a-z][a-z0-9-]{0,15}$")
# A tier's memory as the host writes it, Docker's way: a number (a fraction too), its unit b, k, m,
# g or t (binary, "ib" or "b" after it allowed; none: bytes).
TIER_MEMORY = re.compile(r"^([0-9]{1,15}(?:\.[0-9]{1,3})?) ?([bkmgt]?)(?:i?b)?$", re.IGNORECASE)
TIER_UNITS = {"": 0, "b": 0, "k": 10, "m": 20, "g": 30, "t": 40}
ADDRESS = re.compile(r"^(?=.{1,253}$)[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$")
# A title's characters besides letters and digits (the host's own check is the same).
TITLE_MARKS = frozenset(" .,!?'()+&:-")
STATUS_MAX = 1_000_000
PEOPLE_MAX = 1_000_000
# A status not refreshed for this long makes the portal read-only (the host's job may be stuck),
# and one ahead of the portal's clock by more than FUTURE_SECONDS too (no time the host wrote).
STALE_SECONDS = 300
FUTURE_SECONDS = 60
# The server whose sign-ups the always-admitted names (RESERVED) belong to.
MAIN = "main"


class UpdatePending(Exception):
    """A host's file of a contract version this release does not read."""


def title_ok(value: str) -> bool:
    """Whether a server's title is one the host writes: 1 to 40 letters, digits and TITLE_MARKS."""
    return 1 <= len(value) <= 40 and all(char.isalnum() or char in TITLE_MARKS for char in value)


# The mod loaders a server may report for its extra mods, and a Minecraft version as the host
# writes it.
LOADERS = ("fabric", "forge", "neoforge", "quilt")
# The software a server runs plugins on: its mod target's loader then (servers-status "mods").
PLUGIN_LOADERS = ("paper", "purpur")
# What a server's list may hold (mods.py): mods for its loader, data packs, plugins (Paper, Purpur).
KINDS = ("mod", "datapack", "plugin")
GAME_VERSION = re.compile(r"^[0-9A-Za-z._+-]{1,32}$")


@dataclasses.dataclass(frozen=True)
class ModTarget:
    """What a server's extra mods must fit (servers-status "mods"): its loader and its Minecraft
    version. The host reports it for a server whose mods it applies (mods.py)."""

    loader: str
    minecraft: str
    # The kinds of content the host applies from the list (servers-status "kinds"; without it
    # mods, plugins for a Paper or Purpur server).
    kinds: tuple[str, ...] = ("mod",)


@dataclasses.dataclass(frozen=True)
class Server:  # pylint: disable=too-many-instance-attributes  # the host's entry, field by field
    """A server as the host reports it. host_managed: one the host keeps by its own configuration
    ("kind": "role"), which it never deletes and whose memory tier it does not change on request
    (HOST_REFUSES); the self-service ones are "kind": "panel"."""

    id: str
    instance: str = ""
    title: str = ""
    address: str = ""
    state: str = "active"
    tier: str = ""
    owner: str = ""
    managers: tuple[str, ...] = ()
    stale_grants: tuple[str, ...] = ()
    host_managed: bool = False
    mods: ModTarget | None = None
    # Whether the host starts it when a player on its whitelist joins it in Minecraft.
    wake_on_join: bool = False
    # Whether the host takes a tier request for it (servers-status tier_change); None: the host
    # does not say (an older one), so the tier goes with "kind" (self-service servers alone).
    tier_change: bool | None = None

    @property
    def active(self) -> bool:
        """Whether requests may be made for it (not being made, deleted, nor failed)."""
        return self.state == "active"

    def allows(self, action: str) -> bool:
        """Whether the host takes this lifecycle action for the server: the tier where the host
        says tier_change, else (and every other action) not one of HOST_REFUSES on a server it
        manages itself."""
        if action == "tier" and self.tier_change is not None:
            return self.tier_change
        return not (self.host_managed and action in HOST_REFUSES)

    def href(self, page: str = "") -> str:
        """A page of the server: "" its server page, else packs, join, import or backups."""
        return f"/s/{self.id}/{page}"


# The limits while the host's status has none (a host without self-service): at most 4
# servers, the tiers small and medium, no disk figures.
MAX_EXISTING = 4
GRACE_DAYS = 14
TIERS_ENABLED = ("small", "medium")
# The lifecycle requests' actions and states, and the host's message keys on them the pages know
# (texts srv_<key>; others are shown as a generic text).
LIFECYCLE_ACTIONS = ("create", "delete", "undelete", "grant", "revoke", "transfer", "tier", "title", "duplicate")
REQUEST_STATES = ("queued", "running", "done", "failed")
LIFECYCLE_MESSAGES = frozenset(
    {
        "waiting",
        "running",
        "done",
        "bad_request",
        "bad_version",
        "stale_instance",
        "replayed",
        "name_taken",
        "name_reserved",
        "limit_existing",
        "limit_grace",
        "no_space",
        "panel_failed",
        "isolation_failed",
        "rolled_back",
        "not_found",
        "grace_over",
        "not_allowed",
        "busy",
        "error",
    }
)
# The lifecycle actions the host refuses (not_allowed) for a server it manages itself: the pages
# offer them only for the self-service servers.
HOST_REFUSES = ("delete", "tier")
REQUEST_ID = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{8}$")


@dataclasses.dataclass(frozen=True)
class Limits:  # pylint: disable=too-many-instance-attributes  # the host's limits, field by field
    """The host's limits (servers-status limits): servers at most and how many exist, the days a
    deleted server waits, the tiers a new server may take, the free space and what a creation
    needs (None: not known). known: the host reported them (else the defaults above)."""

    max_existing: int = MAX_EXISTING
    existing: int | None = None
    grace_days: int = GRACE_DAYS
    tiers: tuple[str, ...] = TIERS_ENABLED
    # Each tier's memory in MiB, where the host says it (a tier's "memory", else its "heap").
    tier_memory: tuple[tuple[str, int], ...] = ()
    free_bytes: int | None = None
    create_needs_bytes: int | None = None
    known: bool = False

    def memory_mib(self, tier: str) -> int | None:
        """The tier's memory in MiB, None where the host does not say it."""
        return dict(self.tier_memory).get(tier)

    @property
    def low_space(self) -> bool:
        """Whether the host says a creation does not fit on the disk now."""
        return (
            self.free_bytes is not None
            and self.create_needs_bytes is not None
            and (self.free_bytes < self.create_needs_bytes)
        )


# The software a server may run instead of a modpack (the host's offers; Paper and Purpur only
# while the host lists versions for them).
SOFTWARE = ("vanilla", "paper", "purpur")
# The versions the host offers for a software at most (servers-status vanilla.versions).
OFFERED_MAX = 50


@dataclasses.dataclass(frozen=True)
class Offer:
    """The Minecraft versions the host can run a software on (servers-status "vanilla":
    {"versions", "default"}), oldest first, and the one "" stands for (the newest). Empty while
    the host reports none: then only "" (the newest it supports) may be chosen."""

    versions: tuple[str, ...] = ()
    default: str = ""


def read_offer(value: Any) -> Offer:
    """A software's offer as the host writes it, every version checked (others left out, at most
    OFFERED_MAX, no repeats); a default that is none of them counts as the newest listed."""
    if not isinstance(value, dict):
        return Offer()
    fields = cast(dict[str, Any], value)
    listed: Any = fields.get("versions")
    versions: list[str] = []
    for item in cast(list[Any], listed if isinstance(listed, list) else []):
        if isinstance(item, str) and GAME_VERSION.fullmatch(item) and item not in versions:
            versions.append(item)
    versions = versions[:OFFERED_MAX]
    default = fields.get("default")
    if not (isinstance(default, str) and default in versions):
        default = versions[-1] if versions else ""
    return Offer(tuple(versions), default)


@dataclasses.dataclass(frozen=True)
class Deleted:
    """A deleted server in its grace period (servers-status deleted, by instance): its name, when
    it was deleted and when it is purged."""

    instance: str
    server: str
    deleted: str = ""
    purge_after: str = ""


@dataclasses.dataclass(frozen=True)
class Lifecycle:  # pylint: disable=too-many-instance-attributes  # the host's entry, field by field
    """A lifecycle request as the host reports it (servers-status requests), with its progress
    while it runs (None: none reported)."""

    id: str
    action: str
    server: str
    by: str
    state: str
    message: str
    updated: str
    progress: Progress | None = None


@dataclasses.dataclass(frozen=True)
class Servers:  # pylint: disable=too-many-instance-attributes  # the host's status, field by field
    """Every server the host reports, in the status's order with main first, and whether the
    portal may write (a fresh status: not missing, not older than STALE_SECONDS); the server that
    runs, how many play on it and since when it is empty (None, "": not reported), the limits,
    the deleted servers in their grace period, the lifecycle requests (newest first) and the
    versions vanilla, Paper and Purpur may run on."""

    servers: tuple[Server, ...] = ()
    running: str = ""
    updated: str = ""
    fresh: bool = False
    running_players: int | None = None
    empty_since: str = ""
    limits: Limits = Limits()
    deleted: tuple[Deleted, ...] = ()
    requests: tuple[Lifecycle, ...] = ()
    vanilla: Offer = Offer()
    paper: Offer = Offer()
    purpur: Offer = Offer()
    # Whether the host fetches a modpack from Modrinth on request (packs/<id>/FETCH.json).
    modpack_fetch: bool = False
    # Whether the host copies a server's icon (packs/<id>/ICON.png) into it, mails its crashes to
    # those who asked on their profile (PROFILES_DIR/notifications.json), and duplicates a server
    # on request (the lifecycle action duplicate): the pages offer each only then.
    icon: bool = False
    crash_mails: bool = False
    duplicate: bool = False
    # Whether the host verifies and applies a server's resource pack chosen from Modrinth
    # (mods/<id>/resourcepack.json, resourcepacks.py): the page offers the choice only then.
    resource_packs: bool = False

    def offer(self, software: str) -> Offer:
        """The versions the host offers for a software of SOFTWARE (an empty Offer for another)."""
        return {"vanilla": self.vanilla, "paper": self.paper, "purpur": self.purpur}.get(software, Offer())

    def get(self, server_id: str) -> Server | None:
        """The server of this id, None when there is none."""
        return next((server for server in self.servers if server.id == server_id), None)

    @property
    def existing(self) -> int:
        """How many servers count against the limit: the host's figure, else those being made or
        active."""
        if self.limits.existing is not None:
            return self.limits.existing
        return sum(1 for server in self.servers if server.state in ("creating", "active"))

    def request_states(self) -> dict[str, str]:
        """Each lifecycle request's state, by its id."""
        return {item.id: item.state for item in self.requests}


def read_servers(status_file: Path, now: float, fallback: Iterable[str] = ()) -> Servers:
    """The host's servers-status, every field checked. While the file is missing (not rendered
    yet), the fallback ids (SERVERS), not fresh: the pages show, nothing is written. Unreadable
    for a file that is not as it should be; UpdatePending for another contract version."""
    raw = read_capped(status_file, STATUS_MAX)
    if raw is None:
        return Servers(tuple(Server(server_id) for server_id in fallback))
    data = load(raw, status_file)
    found: list[Server] = []
    for key, value in section(data, "servers").items():
        if ID.fullmatch(key) and isinstance(value, dict):
            server = entry(key, cast(dict[str, Any], value))
            if server is not None:
                found.append(server)
    found.sort(key=lambda server: server.id != MAIN)
    if data.get("wake_on_join") is True:
        found = [dataclasses.replace(server, wake_on_join=True) for server in found]
    running_entry = section(data, "running")
    running = running_entry.get("server")
    running = running if isinstance(running, str) and any(server.id == running for server in found) else ""
    players = running_entry.get("players")
    updated = text(data.get("updated"), TIME)
    return Servers(
        servers=tuple(found),
        running=running,
        updated=updated,
        fresh=bool(updated) and -FUTURE_SECONDS <= now - parse_time(updated) <= STALE_SECONDS,
        running_players=players if running and isinstance(players, int) and 0 <= players <= 10_000 else None,
        empty_since=text(running_entry.get("empty_since"), TIME) if running else "",
        limits=read_limits(section(data, "limits")),
        deleted=read_deleted(section(data, "deleted")),
        requests=read_lifecycle(section(data, "requests")),
        vanilla=read_offer(data.get("vanilla")),
        paper=read_offer(data.get("paper")),
        purpur=read_offer(data.get("purpur")),
        modpack_fetch=data.get("modpack_fetch") is True,
        icon=data.get("icon") is True,
        crash_mails=data.get("crash_mails") is True,
        resource_packs=data.get("resource_packs") is True,
        duplicate=data.get("duplicate") is True,
    )


def count(value: Any, most: int) -> int | None:
    """A whole number from 0 to most, else None."""
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= most else None


def tier_mib(value: Any) -> int | None:
    """A tier's memory ("4g", "3072M", "1.5GiB", "4294967296") in MiB, from 256 MiB to 1 TiB;
    else None."""
    found = TIER_MEMORY.fullmatch(value.strip()) if isinstance(value, str) else None
    if not found:
        return None
    mib = float(found.group(1)) * 2 ** TIER_UNITS[found.group(2).lower()] / (1 << 20)
    return round(mib) if 256 <= mib <= 1 << 20 else None


def read_limits(data: dict[str, Any]) -> Limits:
    """The host's limits, each checked (a missing or broken one: its default); the tiers enabled
    unless they say "enabled": false."""
    if not data:
        return Limits()
    tiers = section(data, "tiers")
    enabled = tuple(
        name
        for name, value in tiers.items()
        if TIERS.fullmatch(name) and isinstance(value, dict) and cast(dict[str, Any], value).get("enabled") is not False
    )
    memory = (
        (name, tier_mib(section(tiers, name).get("memory")) or tier_mib(section(tiers, name).get("heap")))
        for name in enabled[:10]
    )
    return Limits(
        max_existing=count(data.get("max_existing"), 100) or MAX_EXISTING,
        existing=count(data.get("existing"), 100),
        grace_days=count(data.get("grace_days"), 365) or GRACE_DAYS,
        tiers=enabled[:10] if tiers else TIERS_ENABLED,
        tier_memory=tuple((name, mib) for name, mib in memory if mib),
        free_bytes=count(data.get("free_bytes"), 10**18),
        create_needs_bytes=count(data.get("create_needs_bytes"), 10**18),
        known=True,
    )


def read_deleted(data: dict[str, Any]) -> tuple[Deleted, ...]:
    """The deleted servers in their grace period, each checked, the newest deletion first."""
    found: list[Deleted] = []
    for key, value in data.items():
        if not (INSTANCE.fullmatch(key) and isinstance(value, dict)):
            continue
        fields = cast(dict[str, Any], value)
        server = text(fields.get("server"), ID)
        if server:
            deleted, purge = text(fields.get("deleted"), TIME), text(fields.get("purge_after"), TIME)
            found.append(Deleted(instance=key, server=server, deleted=deleted, purge_after=purge))
    return tuple(sorted(found, key=lambda item: item.deleted, reverse=True)[:100])


def read_lifecycle(data: dict[str, Any]) -> tuple[Lifecycle, ...]:
    """The lifecycle requests the host reports, each checked, the newest first."""
    found: list[Lifecycle] = []
    for key, value in data.items():
        if not (REQUEST_ID.fullmatch(key) and isinstance(value, dict)):
            continue
        fields = cast(dict[str, Any], value)
        if fields.get("action") not in LIFECYCLE_ACTIONS or fields.get("state") not in REQUEST_STATES:
            continue
        message = fields.get("message")
        found.append(
            Lifecycle(
                id=key,
                action=str(fields["action"]),
                server=text(fields.get("server"), ID),
                by=text(fields.get("by"), USER),
                state=str(fields["state"]),
                message=message if isinstance(message, str) and message in LIFECYCLE_MESSAGES else "",
                updated=text(fields.get("updated"), TIME),
                progress=read_progress(fields.get("progress")) if fields["state"] == "running" else None,
            )
        )
    return tuple(sorted(found, key=lambda item: item.id, reverse=True)[:200])


def load(raw: bytes, path: Path) -> dict[str, Any]:
    """A host's versioned JSON object; Unreadable when it is none, UpdatePending for another "v"."""
    try:
        data: Any = json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise Unreadable(f"{path} is no JSON") from error
    if not isinstance(data, dict):
        raise Unreadable(f"{path} is no object")
    version: Any = cast(dict[str, Any], data).get("v")
    if not isinstance(version, int) or isinstance(version, bool) or version != VERSION:
        raise UpdatePending(f"{path} has version {version!r}, this release reads {VERSION}")
    return cast(dict[str, Any], data)


def entry(server_id: str, value: dict[str, Any]) -> Server | None:
    """A server's entry, checked; None without a valid instance or state. Without "kind" (a host
    before it reported one) main is the host's own server, every other one self-service."""
    instance, state = value.get("instance"), value.get("state")
    if not (isinstance(instance, str) and INSTANCE.fullmatch(instance) and state in STATES):
        return None
    title = value.get("title")
    owner = text(value.get("owner"), USER)
    kind = value.get("kind")
    return Server(
        id=server_id,
        instance=instance,
        title=title if isinstance(title, str) and title_ok(title) else server_id,
        address=text(value.get("address"), ADDRESS),
        state=str(state),
        tier=text(value.get("tier"), TIERS),
        owner=owner,
        managers=people_names(value.get("managers")),
        stale_grants=people_names(value.get("stale_grants")),
        host_managed=kind == "role" or (kind is None and server_id == MAIN),
        mods=mod_target(value.get("mods")),
        wake_on_join=value.get("wake_on_join") is True,
        tier_change=tier_change if isinstance(tier_change := value.get("tier_change"), bool) else None,
    )


def mod_target(value: Any) -> ModTarget | None:
    """A server's mod target ({"loader", "minecraft", "kinds"}), None without one or for one not
    as it should be (then the server has no mod browser). Its kinds: those the host names that fit
    the loader (plugins only on Paper or Purpur, mods never there; none of them: no target), the
    loader's own without the key."""
    if not isinstance(value, dict):
        return None
    fields = cast(dict[str, Any], value)
    loader, minecraft = fields.get("loader"), text(fields.get("minecraft"), GAME_VERSION)
    if loader not in LOADERS + PLUGIN_LOADERS or not minecraft:
        return None
    own = "plugin" if loader in PLUGIN_LOADERS else "mod"
    if "kinds" not in fields:
        return ModTarget(str(loader), minecraft, (own,))
    named: Any = fields.get("kinds")
    listed = cast(list[Any], named) if isinstance(named, list) else []
    kinds = tuple(kind for kind in KINDS if kind in listed and kind in (own, "datapack"))
    return ModTarget(str(loader), minecraft, kinds) if kinds else None


def people_names(value: Any) -> tuple[str, ...]:
    """The people's names of a list (others left out), at most 100."""
    if not isinstance(value, list):
        return ()
    return tuple(item for item in cast(list[Any], value) if isinstance(item, str) and USER.fullmatch(item))[:100]


@dataclasses.dataclass(frozen=True)
class Person:
    """A person as people.json has them: their groups and their Minecraft names (optional)."""

    groups: frozenset[str] = frozenset()
    minecraft: tuple[str, ...] = ()


def read_people(people_file: Path) -> dict[str, Person] | None:
    """The host's people.json, every field checked; None while it is missing (then only the
    proxy's headers count). Unreadable or UpdatePending as read_servers."""
    raw = read_capped(people_file, PEOPLE_MAX)
    if raw is None:
        return None
    found: dict[str, Person] = {}
    for name, value in section(load(raw, people_file), "people").items():
        if not (USER.fullmatch(name) and isinstance(value, dict)):
            continue
        fields = cast(dict[str, Any], value)
        groups: Any = fields.get("groups")
        found[name] = Person(
            groups=frozenset(people_names(groups)),
            minecraft=names(fields.get("minecraft"), 20),
        )
    return found


def in_people(people: dict[str, Person] | None, user: str, groups: frozenset[str]) -> bool:
    """Whether people.json has the person in one of the groups (True while people.json is
    missing: the proxy's headers decide then)."""
    return people is None or bool(groups & people.get(user, Person()).groups)


def owner_shown(server: Server, people: dict[str, Person] | None, admin_groups: frozenset[str]) -> str:
    """The owner the pages name: "" when there is none, or they are no admin any more."""
    if not server.owner or not in_people(people, server.owner, admin_groups):
        return ""
    return server.owner


# pylint: disable-next=too-many-arguments,too-many-positional-arguments  # a whitelist's sources
def whitelisted(
    user: str,
    server: Server,
    states: list[dict[str, Any]],
    own_names: Iterable[str],
    reserved: frozenset[str],
    host_names: bool = True,
) -> bool:
    """Whether the person is on the server's whitelist (they may start it): a sign-up of their
    own approved there, or one of their Minecraft names (own_names) approved there or among the
    always-admitted names (reserved: main's alone). Names the host gives (host_names: people.json's)
    count so; a person's own (their profile's: their word alone, no proof that the account is
    theirs) only for a sign-up they made themselves, never for another person's, nor a reserved
    name. Only the sign-ups of the server's instance count (one written before instances: main's of
    0.4)."""
    approved = [
        state
        for state in states
        if state.get("status") == "approved" and state.get("instance", server.instance) == server.instance
    ]
    if any(state.get("kind") == "self" and state.get("requested_by") == user for state in approved):
        return True
    if not host_names:
        approved = [state for state in approved if state.get("requested_by") == user]
        reserved = frozenset()
    own = {name.casefold() for name in own_names}
    allowed = {str(state.get("name", "")).casefold() for state in approved} | {name.casefold() for name in reserved}
    return bool(own & allowed)
