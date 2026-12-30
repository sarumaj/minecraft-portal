"""The server's controls: the control folder (CONTROL_DIR), shared with the host's
control job, where the control mode leaves one small request per action (start, stop,
restart, a backup, a restore, a player's operator rights, kick, ban, pardon, the settings); the
host's status file (CONTROL_STATUS_FILE, read only): the server's state, who is online, its
version and modpack, the operators, the bans, the settings and each request's state; and the
world backups (BACKUPS_DIR, read only), which view lists and serves to the maintainers.

A request is <id>.json, written whole under a hidden name and linked into place (the host passes
over hidden files). Nothing here acts on the server: the host reads every request as untrusted
and does the work.
"""

from __future__ import annotations

import dataclasses
import datetime
import ipaddress
import json
import os
import re
import secrets
import urllib.parse
from pathlib import Path
from typing import Any, cast

from . import packs
from .gamerules import read_gamerules
from .imports import stamp, write_json
from .packs import PackRefused
from .logs import Line, lines_of, redact
from .progress import Progress, ResourcePackReport, Result, read_progress, read_result, resource_pack_report
from .security import Unreadable, read_capped, read_object

# A server's id and its instance (the one creation it is): every request names both, and the
# host's status has an entry per server.
SERVER = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
INSTANCE = re.compile(r"^[0-9a-f]{32}$")
MAIN = "main"
# A request's id: its UTC time and 8 random hex digits (sorts as it was made).
ID = re.compile(r"^\d{8}T\d{6}Z-[0-9a-f]{8}$")
INCOMING = re.compile(r"^\.incoming-[0-9a-f]{16}\.json$")
ACTIONS = (
    "start",
    "stop",
    "restart",
    "backup",
    "restore",
    "op",
    "deop",
    "kick",
    "ban",
    "pardon",
    "settings",
    "command",
    "ban_ip",
    "pardon_ip",
    "reset_player",
    "keep_awake",
    "new_world",
    "reset_dimension",
    "gamerules",
    "file_write",
)
# The world's actions (the host stops the server, backs the world up and starts it again): a new
# world (a seed, the same seed, a type, structures) and one dimension reset; owners and admins.
WORLD_ACTIONS = ("new_world", "reset_dimension")
# A seed as typed: empty (random) or a few plain characters (Minecraft hashes a text seed).
SEED = re.compile(r"^[A-Za-z0-9 _.,:+-]{0,32}$")
LEVEL_TYPES = ("normal", "flat", "large_biomes", "amplified")
# The world's types as the host may report them (LEVEL_TYPES and those made elsewhere).
LEVEL_TYPES_SEEN = (*LEVEL_TYPES, "single_biome", "other")
DIMENSIONS = ("overworld", "nether", "end")
RESET_DIMENSIONS = ("nether", "end")
PLAYER_ACTIONS = ("op", "deop", "kick", "ban", "pardon", "ban_ip", "pardon_ip", "reset_player")
# The player actions for a server's owner and the admins alone: an IP ban and its pardon (an
# address is personal data), and one player's data deleted.
OWNER_ACTIONS = ("ban_ip", "pardon_ip", "reset_player")
# A ban's reason: one line of at most 100 characters, without control characters, lone
# surrogates, quotes, backslashes, $, backticks or formatting codes (the host passes it to the
# console as data, never through a shell).
REASON = re.compile(r'^[^\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff"\\$`§]{0,100}$')
# A banned address as the server lists it (IPv4, IPv6; ip_address checks it whole).
IP = re.compile(r"^[0-9A-Fa-f.:]{2,39}$")
# Who made a ban, as the server lists it.
SOURCE = re.compile(r"^[^\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]{1,64}$")
# A Minecraft name (online mode: Mojang's accounts).
PLAYER = re.compile(r"^[A-Za-z0-9_]{3,16}$")
# A person's name as the proxy passes it (Remote-User).
USER = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
# A world backup's name: letters, digits, space, ".", "_", "+", "-", "(", ")", starting with a
# letter or digit, no "..", ending in .tar.gz (the pack job names its own
# <UTC time>-before-<modpack>.tar.gz, the host's control <UTC time>-manual.tar.gz).
BACKUP = re.compile(r"^(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,200}\.tar\.gz$")
BACKUP_TIME = re.compile(r"^(\d{4}-\d{2}-\d{2})T(\d{2})(\d{2})(\d{2})Z-(.+)\.tar\.gz$")
# The server's states the host reports.
STATES = ("online", "starting", "sleeping", "stopped", "failed", "busy")
REQUEST_STATES = ("queued", "running", "done", "failed")
# The host's message keys on a request the page knows (texts ctl_<key>); others are shown as a
# generic text.
MESSAGES = frozenset(
    {
        "waiting",
        "running",
        "done",
        "next_start",
        "file_changed",
        "already_running",
        "not_running",
        "rate_limited",
        "no_pack",
        "start_failed",
        "stop_failed",
        "unknown_backup",
        "bad_backup",
        "too_new",
        "no_space",
        "unhealthy",
        "rollback_failed",
        "locked",
        "inventory_op",
        "unknown_player",
        "bad_request",
        "error",
        "other_running",
        "replace_refused",
        "waiting_slot",
        "not_routed",
        "stale_instance",
        "not_allowed",
        "timeout",
        "awake_max",
    }
)
# The settings the maintainers may change, each with the values it may take (the host checks
# the same): the difficulty and the default game mode apply at once (the console), the others at
# the server's next start.
SETTINGS: dict[str, tuple[str, ...]] = {
    "difficulty": ("peaceful", "easy", "normal", "hard"),
    "gamemode": ("survival", "creative", "adventure"),
    "pvp": ("true", "false"),
    "view_distance": tuple(str(number) for number in range(3, 33)),
    "simulation_distance": tuple(str(number) for number in range(3, 33)),
    "max_players": tuple(str(number) for number in range(1, 101)),
}
LIVE_SETTINGS = ("difficulty", "gamemode")
# The options page's settings (/s/<id>/options): switches and numbers, each with the values it
# may take, and the free texts (OPTION_TEXTS' checks: option_text); all apply at the next start.
# Only owners and admins switch command blocks on (enable_command_block: a manager could
# otherwise build machines that run any command); anyone with server.settings switches them off.
BOOLEAN = ("true", "false")
OPTIONS: dict[str, tuple[str, ...]] = {
    "hardcore": BOOLEAN,
    "force_gamemode": BOOLEAN,
    "enable_command_block": BOOLEAN,
    "allow_flight": BOOLEAN,
    "spawn_protection": tuple(str(number) for number in range(0, 65)),
    "allow_nether": BOOLEAN,
    "spawn_monsters": BOOLEAN,
    "spawn_animals": BOOLEAN,
    "spawn_npcs": BOOLEAN,
    "require_resource_pack": BOOLEAN,
}
OPTION_TEXTS = ("motd", "resource_pack", "resource_pack_sha1")
COMMAND_BLOCKS = "enable_command_block"
# The options page's groups, in its order.
OPTION_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("game", ("hardcore", "force_gamemode", "enable_command_block", "allow_flight", "spawn_protection")),
    ("world", ("allow_nether", "spawn_monsters", "spawn_animals", "spawn_npcs")),
    ("look", ("motd",)),
    ("resource_pack", ("resource_pack", "resource_pack_sha1", "require_resource_pack")),
)
# Every setting's key in server.properties (its key with "-" for "_").
PROPERTIES = {key: key.replace("_", "-") for key in (*SETTINGS, *OPTIONS, *OPTION_TEXTS)}
# The message of the day: at most two lines (sent with the two characters \n between them) of
# MOTD_LINE characters each, the § formatting codes not counted; no control characters, nor the
# characters an env file or a shell treats specially.
MOTD_LINE = 59
MOTD_MAX = 256
MOTD_UNSAFE = re.compile(r'[\x00-\x1f\x7f-\x9f\u2028\u2029"\\$`]')
FORMATTING = re.compile(r"§[0-9a-fk-or]")
# A resource pack's address (https, printable ASCII without quotes, spaces and the like) and its SHA-1; "" none.
RESOURCE_PACK = re.compile(r"^(?:https://[A-Za-z0-9._~:/?#\[\]@!&()*+,;=%-]{1,504})?$")
RESOURCE_PACK_SHA1 = re.compile(r"^(?:[0-9a-f]{40})?$")
# A value the server's own server.properties holds, as the host reports it.
PROPERTY_MAX = 512
# A console command (console.py) at most, the characters it may not hold, and the lines of the
# host's answer shown at most.
COMMAND_MAX = 256
UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")
OUTPUT_LINES = 20
# Requests not finished at most (each person's starts are capped besides).
WAITING_MAX = 10
# How often a person may keep a server awake an hour (each keep_awake postpones its sleep by
# AWAKE_MINUTES; the host caps it at an hour from now and counts every person's).
KEEP_AWAKE_PER_HOUR = 4
AWAKE_MINUTES = 15
# The reserved by of a start the host made for a player joining in Minecraft (wake on join).
BY_JOIN = "join"
# The actions refused while one of the same is not finished for the server (a double click would
# mean two countdowns and two starts, two backups rotating the kept ones, two restores).
ONCE_ACTIONS = ("stop", "restart", "backup", "restore", "new_world", "reset_dimension")
REQUEST_MAX = 4096
STATUS_MAX = 1_000_000
# The requests listed on the page at most.
SHOWN_MAX = 20
# A status not refreshed for this long is shown as old (the host's job may have stopped).
STALE_SECONDS = 300


class ControlRefused(PackRefused):
    """A control request turned down; the message is a message key (ui.MESSAGES)."""


@dataclasses.dataclass(frozen=True)
class Request:  # pylint: disable=too-many-instance-attributes  # the host's request entry, field by field
    """A request as the page lists it, with the host's state of it."""

    id: str
    action: str
    by: str
    created: str
    state: str
    message: str
    # A console command's (action command): what was sent, and the host's redacted answer.
    command: str = ""
    output: tuple[Line, ...] = ()
    # A start the host made for a player who joined in Minecraft (by BY_JOIN, via "join"): their name.
    player: str = ""

    @property
    def by_join(self) -> bool:
        """Whether the host made it for a player joining in Minecraft (wake on join)."""
        return self.by == BY_JOIN and bool(self.player)

    # The archive a backup request made (the host's optional backup), "" not reported.
    backup: str = ""


@dataclasses.dataclass(frozen=True)
class Ban:
    """A ban as the server's own list has it: the name or the address, when, by whom, why, and
    until when ("forever", a time, or "" not known)."""

    who: str
    created: str = ""
    source: str = ""
    reason: str = ""
    expires: str = ""


@dataclasses.dataclass(frozen=True)
class World:
    """The world as the host read it: its seed ("" not known), type (LEVEL_TYPES_SEEN, "" not
    known), whether structures are made, the dimensions with data on disk, and when it was read."""

    seed: str = ""
    level_type: str = ""
    structures: bool | None = None
    dimensions: tuple[str, ...] = ()
    read: str = ""


@dataclasses.dataclass(frozen=True)
class Status:  # pylint: disable=too-many-instance-attributes  # the host's status, field by field
    """The host's status, checked: what the server page shows (result: how its last job ended)."""

    state: str = ""
    server_id: str = MAIN
    players: tuple[str, ...] = ()
    max_players: int = 0
    version: str = ""
    pack: str = ""
    # What the host says the server runs: software "vanilla", "modpack" (an upload's: its loader in
    # loader) or a loader's key ("" not reported), the loader's own version (software.py).
    software: str = ""
    loader: str = ""
    loader_version: str = ""
    # The Minecraft version the world was last saved by (level.dat's), "" not known or no world:
    # the host refuses anything older.
    world_version: str = ""
    sleep_minutes: int = 0
    # Since when nobody plays, when the host puts it to sleep if nobody joins (keep-awakes
    # included) and until when a keep-awake holds it ("": not reported).
    empty_since: str = ""
    sleeps_at: str = ""
    awake_until: str = ""
    updated: str = ""
    stale: bool = True
    ops: tuple[str, ...] = ()
    inventory_ops: tuple[str, ...] = ()
    bans: tuple[str, ...] = ()
    # The server's own lists, as the host read them (lists_read): its bans with their details
    # (None: not reported, bans alone), its banned addresses, its whitelist (None: not reported).
    ban_list: tuple[Ban, ...] | None = None
    ip_bans: tuple[Ban, ...] = ()
    whitelist: tuple[str, ...] | None = None
    lists_read: str = ""
    settings: dict[str, str] = dataclasses.field(default_factory=dict[str, str])
    # The settings as the server's own server.properties holds them (by their keys here), None
    # while the host does not report it; when it was read.
    properties: dict[str, str] | None = None
    properties_read: str = ""
    # The game rules as the server has them (gamerule_spec's alone, by its own names; None: not
    # reported, then there is no editor) and when they were read.
    gamerules: dict[str, str] | None = None
    gamerules_read: str = ""
    locked: frozenset[str] = frozenset()
    restart_pending: bool = False
    requests: tuple[Request, ...] = ()
    progress: Progress | None = None
    result: Result | None = None
    # The extra mods (mods.py): the list's time the server started with ("" not reported), and
    # the projects it could not install.
    mods_applied: str = ""
    mods_failed: tuple[str, ...] = ()
    # The world as the host read it (None: not reported; then this host takes no world action).
    world: World | None = None
    resource_pack: ResourcePackReport | None = None  # the pack chosen from Modrinth (resourcepacks.py)

    @property
    def startable(self) -> bool:
        """Whether a start may be asked for: the server neither runs nor is being changed."""
        return self.state not in ("online", "starting", "busy")

    @property
    def resettable(self) -> bool:
        """Whether one player's data may be deleted: the server, as a fresh status says, does
        not run (stopped or sleeping)."""
        return not self.stale and self.state in ("stopped", "sleeping")

    @property
    def running(self) -> bool:
        """Whether the server runs (online or starting): it may be stopped or restarted."""
        return self.state in ("online", "starting")


@dataclasses.dataclass(frozen=True)
class Backup:
    """A world backup as the page lists it: its name, size, time and why it was made."""

    name: str
    size: int
    time: str
    reason: str
    # A manual backup's name given when it was asked for (label_of), "" none.
    label: str = ""


def names(value: Any, limit: int = 200) -> tuple[str, ...]:
    """The Minecraft names of a list (others left out), at most limit."""
    if not isinstance(value, list):
        return ()
    return tuple(item for item in cast(list[Any], value) if isinstance(item, str) and PLAYER.fullmatch(item))[:limit]


def whole(value: Any, least: int, most: int) -> int:
    """A whole number within least and most, else least."""
    return value if isinstance(value, int) and not isinstance(value, bool) and least <= value <= most else least


def text(value: Any, pattern: re.Pattern[str]) -> str:
    """A string the pattern matches, else ""."""
    return value if isinstance(value, str) and pattern.fullmatch(value) else ""


TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
# A Modrinth project's id (mods.PROJECT).
MOD_PROJECT = re.compile(r"^[A-Za-z0-9]{8}$")
VERSION = re.compile(r"^[0-9A-Za-z._+-]{1,32}$")
PACK = re.compile(r"^[A-Za-z0-9._-]{1,100}\.mrpack$")
SOFTWARE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")


def section(data: dict[str, Any], key: str) -> dict[str, Any]:
    """A part of the status that is an object, else {}."""
    found = data.get(key)
    return cast(dict[str, Any], found) if isinstance(found, dict) else {}


def read_servers_section(status_file: Path) -> dict[str, Any]:
    """The host's status's servers (servers: an entry per server id), {} while the file is
    missing or not as it should be."""
    try:
        data: Any = json.loads(read_capped(status_file, STATUS_MAX) or b"{}")
    except Unreadable, ValueError, RecursionError:
        return {}
    return section(cast(dict[str, Any], data), "servers") if isinstance(data, dict) else {}


def every_request_state(status_file: Path) -> dict[str, str]:
    """The state of every server's requests the host reports, by request id."""
    found: dict[str, str] = {}
    for entry in read_servers_section(status_file).values():
        if isinstance(entry, dict):
            found |= {item.id: item.state for item in request_states(section(cast(dict[str, Any], entry), "requests"))}
    return found


def read_status(
    status_file: Path, now: float, server_id: str = MAIN, instance: str = "", every: dict[str, Any] | None = None
) -> Status:
    """The host's status of a server (servers.<id>), every field checked (anything else left
    out); an empty Status of that server while the file is missing or not as it should be, or
    its entry names another instance than the one given (the page then says the state is not
    known). every: the file's servers section read once already (read_servers_section), for a
    caller that reads every server's."""
    root = section(read_servers_section(status_file) if every is None else every, server_id)
    if instance and root.get("instance", instance) != instance:
        return Status(server_id=server_id)
    server, players, settings = section(root, "server"), section(root, "players"), section(root, "settings")
    updated = text(server.get("updated"), TIME)
    values = section(settings, "values")
    locked: Any = settings.get("locked")
    mods_part = section(server, "mods")
    failed: Any = mods_part.get("failed")
    return Status(
        server_id=server_id,
        state=str(server.get("state")) if server.get("state") in STATES else "",
        players=names(server.get("players")),
        max_players=whole(server.get("max_players"), 0, 10_000),
        version=text(server.get("version"), VERSION),
        pack=text(server.get("pack"), PACK),
        software=text(server.get("software"), SOFTWARE),
        loader=text(server.get("loader"), SOFTWARE),
        loader_version=text(server.get("loader_version"), VERSION),
        world_version=text(server.get("world_version"), VERSION),
        sleep_minutes=whole(server.get("sleep_minutes"), 0, 100_000),
        empty_since=text(server.get("empty_since"), TIME),
        sleeps_at=text(server.get("sleeps_at"), TIME),
        awake_until=text(server.get("awake_until"), TIME),
        updated=updated,
        stale=not updated or now - parse_time(updated) > STALE_SECONDS,
        ops=names(players.get("ops")),
        inventory_ops=names(players.get("inventory_ops")),
        bans=names(players.get("bans"), 1000),
        ban_list=bans_of(players.get("ban_list"), "name", PLAYER),
        ip_bans=bans_of(players.get("ip_bans"), "ip", IP) or (),
        whitelist=names(players.get("whitelist"), 1000) if isinstance(players.get("whitelist"), list) else None,
        lists_read=text(players.get("lists_read"), TIME),
        settings={
            key: str(values[key]) for key, allowed in (SETTINGS | OPTIONS).items() if str(values.get(key)) in allowed
        }
        | {
            key: values[key]
            for key in OPTION_TEXTS
            if isinstance(values.get(key), str) and option_text(key, values[key])
        },
        properties=read_properties(settings.get("properties")),
        properties_read=text(settings.get("properties_read"), TIME),
        gamerules=read_gamerules(settings.get("gamerules")),
        gamerules_read=text(settings.get("gamerules_read"), TIME),
        locked=frozenset(
            item
            for item in cast(list[Any], locked if isinstance(locked, list) else [])
            if isinstance(item, str) and item in PROPERTIES
        ),
        restart_pending=settings.get("restart_pending") is True,
        requests=request_states(section(root, "requests")),
        progress=read_progress(server.get("progress")) if server.get("state") in ("starting", "busy") else None,
        result=read_result(server.get("result")),
        mods_applied=text(mods_part.get("applied"), TIME),
        mods_failed=tuple(
            item
            for item in cast(list[Any], failed if isinstance(failed, list) else [])
            if isinstance(item, str) and MOD_PROJECT.fullmatch(item)
        )[:100],
        world=read_world(server.get("world")),
        resource_pack=resource_pack_report(server.get("resource_pack")),
    )


SEED_SEEN = re.compile(r"^-?[0-9]{1,20}$")


def read_world(value: Any) -> World | None:
    """The status's world part, each field checked (a wrong one left out), None without one."""
    if not isinstance(value, dict):
        return None
    part = cast(dict[str, Any], value)
    dimensions: Any = part.get("dimensions")
    structures = part.get("structures")
    return World(
        seed=text(part.get("seed"), SEED_SEEN),
        level_type=str(part["level_type"]) if part.get("level_type") in LEVEL_TYPES_SEEN else "",
        structures=structures if isinstance(structures, bool) else None,
        dimensions=tuple(
            item for item in DIMENSIONS if isinstance(dimensions, list) and item in cast(list[Any], dimensions)
        ),
        read=text(part.get("read"), TIME),
    )


def read_properties(value: Any) -> dict[str, str] | None:
    """The settings of the host's copy of server.properties (keys as there, PROPERTIES'), by
    their keys here: each one a string of at most PROPERTY_MAX characters without control
    characters (a value outside this portal's choices too: it is what the server has), others
    left out; None for no object."""
    if not isinstance(value, dict):
        return None
    found = cast(dict[str, Any], value)
    return {
        key: found[name]
        for key, name in PROPERTIES.items()
        if isinstance(found.get(name), str) and len(found[name]) <= PROPERTY_MAX and not UNSAFE.search(found[name])
    }


def motd_of(typed: str) -> str:
    """A message of the day as typed (lines in a text box) as it is sent: its lines joined by
    the two characters \\n, a last empty line left out (not checked: option_text)."""
    return typed.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n").replace("\n", "\\n")


def motd_lines(value: str) -> list[str]:
    """A message of the day as sent or reported (motd_of) in its lines."""
    return value.split("\\n")


def option_text(key: str, value: str) -> bool:
    """Whether a free text option's value (motd_of's for the MOTD) may be sent: MOTD's
    lines and characters, an https resource pack, a SHA-1 in lower case; "" for each (none)."""
    if key == "motd":
        lines = motd_lines(value)
        return (
            len(value) <= MOTD_MAX
            and len(lines) <= 2
            and all(
                not MOTD_UNSAFE.search(line)
                and "§" not in FORMATTING.sub("", line)
                and len(FORMATTING.sub("", line)) <= MOTD_LINE
                for line in lines
            )
        )
    if key == "resource_pack":
        if not value:
            return True
        if not RESOURCE_PACK.fullmatch(value):
            return False
        try:
            address = urllib.parse.urlsplit(value)
            port = address.port
        except ValueError:
            return False
        return bool(address.hostname) and "@" not in address.netloc and port != 0
    return key == "resource_pack_sha1" and bool(RESOURCE_PACK_SHA1.fullmatch(value))


def bans_of(value: Any, key: str, pattern: re.Pattern[str]) -> tuple[Ban, ...] | None:
    """The bans of a list the host reports (key: the name or the address, which pattern
    matches; each other field checked, else ""), at most 1000; None for no list."""
    if not isinstance(value, list):
        return None
    found: list[Ban] = []
    for item in cast(list[Any], value)[:1000]:
        if not isinstance(item, dict):
            continue
        entry = cast(dict[str, Any], item)
        who = text(entry.get(key), pattern)
        if who and (pattern is not IP or is_address(who)):
            expires = entry.get("expires")
            # A player's ban is shown to the managers: any address in it masked (logs.redact).
            source, reason = text(entry.get("source"), SOURCE), text(entry.get("reason"), REASON)
            found.append(
                Ban(
                    who,
                    text(entry.get("created"), TIME),
                    source if pattern is IP else redact(source),
                    reason if pattern is IP else redact(reason),
                    expires if expires == "forever" else text(expires, TIME),
                )
            )
    return tuple(found)


def is_address(value: str) -> bool:
    """Whether a string is an IPv4 or IPv6 address (no zone)."""
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def player_request(form: dict[str, str], role: str) -> dict[str, str]:
    """A player action's request fields from its form: the action, the name (an address for
    pardon_ip), a ban's reason when one was given, the role for OWNER_ACTIONS; ControlRefused
    with the message key when the form is not one (player_action, player_name, player_reason,
    player_owners, player_confirm)."""
    action = form.get("action", "")
    if action not in PLAYER_ACTIONS:
        raise ControlRefused("player_action")
    if action in OWNER_ACTIONS and role not in ("admin", "owner"):
        raise ControlRefused("player_owners")
    fields = {"action": action}
    if action == "pardon_ip":
        address = form.get("ip", "").strip()
        if not (IP.fullmatch(address) and is_address(address)):
            raise ControlRefused("player_name")
        return fields | {"ip": address, "role": role}
    player = form.get("player", "").strip()
    if not PLAYER.fullmatch(player):
        raise ControlRefused("player_name")
    fields["player"] = player
    reason = " ".join(form.get("reason", "").split())
    if action in ("ban", "ban_ip") and reason:
        if not REASON.fullmatch(reason):
            raise ControlRefused("player_reason")
        fields["reason"] = reason
    if action == "reset_player" and form.get("confirm", "").strip().casefold() != player.casefold():
        raise ControlRefused("player_confirm")
    return fields | ({"role": role} if action in OWNER_ACTIONS else {})


def check_player(fields: dict[str, str], status: Status) -> None:
    """A player action's checks against the host's status: an IP ban for a player online, a
    pardon for an address the server lists, one player's data deleted while the server does not
    run (a fresh status that says stopped or sleeping); ControlRefused (player_not_online,
    player_unknown_ip, player_reset_running)."""
    action = fields["action"]
    if action == "ban_ip" and fields["player"].casefold() not in {name.casefold() for name in status.players}:
        raise ControlRefused("player_not_online")
    if action == "pardon_ip" and fields["ip"] not in {item.who for item in status.ip_bans}:
        raise ControlRefused("player_unknown_ip")
    if action == "reset_player" and not status.resettable:
        raise ControlRefused("player_reset_running")


def command_text(value: Any) -> str:
    """A console command as the host reports it back: one line of at most COMMAND_MAX printable
    characters, masked like the log (logs.redact), else ""."""
    if not isinstance(value, str) or not 0 < len(value) <= COMMAND_MAX or UNSAFE.search(value):
        return ""
    return redact(value)


def parse_time(value: str) -> float:
    """A UTC time as the files keep it, in seconds; 0 for one that is no time (no such day)."""
    try:
        moment = datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.UTC)
    except ValueError:
        return 0.0
    return moment.timestamp()


def request_states(found: dict[str, Any]) -> tuple[Request, ...]:
    """The requests the host reports, each checked, the newest first (the page shows SHOWN_MAX)."""
    listed: list[Request] = []
    for key, value in found.items():
        if not (ID.fullmatch(key) and isinstance(value, dict)):
            continue
        entry = cast(dict[str, Any], value)
        if entry.get("action") not in ACTIONS or entry.get("state") not in REQUEST_STATES:
            continue
        message = entry.get("message")
        listed.append(
            Request(
                id=key,
                action=str(entry["action"]),
                by=text(entry.get("by"), USER),
                created=text(entry.get("created"), TIME),
                state=str(entry["state"]),
                message=message if isinstance(message, str) and message in MESSAGES else "",
                command=command_text(entry.get("command")) if entry["action"] == "command" else "",
                output=lines_of(entry.get("output"), OUTPUT_LINES),
                player=text(entry.get("player"), PLAYER) if entry.get("via") == "join" else "",
                backup=text(entry.get("backup"), BACKUP) if entry["action"] == "backup" else "",
            )
        )
    return tuple(sorted(listed, key=lambda item: item.id, reverse=True))


# The requests.


def new_id(now: float) -> str:
    """A new request's id."""
    return datetime.datetime.fromtimestamp(now, datetime.UTC).strftime("%Y%m%dT%H%M%SZ-") + secrets.token_hex(4)


def read_request(control_dir: Path, request_id: str) -> dict[str, Any] | None:
    """A request as written here (its action, who and when), None when it is missing or not one."""
    request = read_object(control_dir / f"{request_id}.json", REQUEST_MAX)
    if request is None:
        return None
    checks = (
        request.get("id") == request_id,
        request.get("action") in ACTIONS,
        isinstance(request.get("by"), str),
        isinstance(request.get("created"), str) and TIME.fullmatch(str(request.get("created"))) is not None,
        SERVER.fullmatch(str(request.get("server", MAIN))) is not None,
        INSTANCE.fullmatch(str(request.get("instance", "0" * 32))) is not None,
    )
    return request if all(checks) else None


def request_ids(folder: Path) -> list[str]:
    """The ids of the requests in a folder (regular files <id>.json; hidden ones, links and others
    left out), oldest first; Unreadable when the folder cannot be read."""
    try:
        with os.scandir(folder) as entries:
            found = sorted(
                entry.name.removesuffix(".json")
                for entry in entries
                if entry.name.endswith(".json") and entry.is_file(follow_symlinks=False)
            )
    except OSError as error:
        raise Unreadable(f"{folder}: {error.strerror}") from error
    return [request_id for request_id in found if ID.fullmatch(request_id)]


def list_requests(control_dir: Path) -> list[dict[str, Any]]:
    """Every request in the folder (hidden ones and others left out), oldest first."""
    requests = (read_request(control_dir, request_id) for request_id in request_ids(control_dir))
    return [request for request in requests if request is not None]


def unfinished(requests: list[dict[str, Any]], states: dict[str, str]) -> list[dict[str, Any]]:
    """The requests the host has not finished (states: by request id; no state yet, queued or
    running). The host keeps the state of every request whose file is still there, and removes
    the files of finished ones a day after (so the starts of the last hour can be counted here;
    the docker backend's engine removes them sooner beyond its OUTCOMES_MAX outcomes kept)."""
    return [request for request in requests if states.get(str(request["id"]), "queued") in ("queued", "running")]


def of_server(requests: list[dict[str, Any]], server_id: str, instance: str) -> list[dict[str, Any]]:
    """The requests for the server's instance (one written before instances: main's)."""
    return [
        request
        for request in requests
        if request.get("server", MAIN) == server_id and request.get("instance", instance) == instance
    ]


# pylint: disable-next=too-many-arguments,too-many-positional-arguments  # a start's parts
def check_start(
    requests: list[dict[str, Any]], status: Status, instance: str, user: str, now: float, per_hour: int
) -> None:
    """ControlRefused unless a start may be asked for now: the server neither runs nor is being
    changed, no start is waiting already, and the person asked fewer than per_hour times in the
    last hour (requests and status of one server's instance: those of others are left out)."""
    if not status.startable:
        raise ControlRefused("server_running")
    requests = of_server(requests, status.server_id, instance)
    waiting = unfinished(requests, {item.id: item.state for item in status.requests})
    if any(request["action"] == "start" for request in waiting):
        raise ControlRefused("start_waiting")
    hour_ago = stamp(now - 3600)
    mine = [r for r in requests if r["action"] == "start" and r["by"] == user and str(r["created"]) >= hour_ago]
    if len(mine) >= per_hour:
        raise ControlRefused("start_limit")


# pylint: disable-next=too-many-arguments,too-many-positional-arguments  # a keep-awake's parts
def check_awake(
    requests: list[dict[str, Any]], status: Status, instance: str, user: str, now: float, per_hour: int
) -> None:
    """ControlRefused unless the person may keep the server awake now: a fresh status says it is
    online and when it sleeps (a host that reports sleeps_at takes keep_awake), none of theirs is
    unfinished, and they asked fewer than per_hour times in the last hour."""
    if status.stale or status.state != "online" or not status.sleeps_at:
        raise ControlRefused("awake_not_online")
    requests = [
        request
        for request in of_server(requests, status.server_id, instance)
        if request["action"] == "keep_awake" and request["by"] == user
    ]
    if unfinished(requests, {item.id: item.state for item in status.requests}):
        raise ControlRefused("awake_waiting")
    if sum(1 for request in requests if str(request["created"]) >= stamp(now - 3600)) >= per_hour:
        raise ControlRefused("awake_limit")


def woken(status: Status) -> Request | None:
    """The start that made the server run now (the newest start done or under way, with no stop,
    restart or restore done or under way after it), while it is online or starting; None when
    not known."""
    if not status.running:
        return None
    for item in status.requests:
        if item.state not in ("running", "done"):
            continue
        if item.action == "start":
            return item
        if item.action in ("stop", "restart", "restore"):
            return None
    return None


def check_once(requests: list[dict[str, Any]], status: Status, instance: str, action: str) -> None:
    """ControlRefused("action_waiting") when the action is one of ONCE_ACTIONS and one of the same
    is not finished for the server's instance yet (requests and status of that server)."""
    if action not in ONCE_ACTIONS:
        return
    waiting = unfinished(
        of_server(requests, status.server_id, instance), {item.id: item.state for item in status.requests}
    )
    # A new world and a dimension reset exclude each other: both replace the world.
    group = WORLD_ACTIONS if action in WORLD_ACTIONS else (action,)
    if any(request["action"] in group for request in waiting):
        raise ControlRefused("action_waiting")


def request_time(request_id: str) -> float:
    """When a request was made, by its id (ID's form); 0 for one that is not."""
    if not ID.fullmatch(request_id):
        return 0.0
    try:
        moment = datetime.datetime.strptime(request_id[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.UTC)
    except ValueError:
        return 0.0
    return moment.timestamp()


# pylint: disable-next=too-many-arguments,too-many-positional-arguments  # a request's parts
def write_request(
    control_dir: Path, request: dict[str, Any], server: tuple[str, str], states: dict[str, str], now: float
) -> str:
    """Leaves a request for the host (id, the server it is for and its instance, created and the
    fields given) and returns its id; ControlRefused("control_waiting") while WAITING_MAX are
    not finished (of every server: one folder; states: every server's requests' states)."""
    packs.remove_stale(control_dir, now, INCOMING)
    if len(unfinished(list_requests(control_dir), states)) >= WAITING_MAX:
        raise ControlRefused("control_waiting")
    server_id, instance = server
    request_id = new_id(now)
    folder = os.open(control_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        data = {"id": request_id, "server": server_id, "instance": instance, **request, "created": stamp(now)}
        write_json(control_dir, folder, f"{request_id}.json", data)
        os.fsync(folder)
    finally:
        os.close(folder)
    return request_id


def settings_request(form: dict[str, str], status: Status, command_blocks: bool = False) -> dict[str, str]:
    """The settings of the form (the server page's or the options page's) a maintainer changed
    (each field's value other than the one the page showed, shown_<key>), but those the
    deployment sets, each one of its values or a text option_text allows; so a page shown before
    another maintainer's change does not undo it. A free text left empty is sent as "" (none).
    command_blocks: whether the person may switch command blocks on (owners and admins).
    ControlRefused("settings_invalid") for a value that is none of its values,
    ("settings_command_blocks") for command blocks switched on by someone else, ("settings_none")
    for nothing to change."""
    chosen: dict[str, str] = {}
    for key, allowed in (SETTINGS | OPTIONS).items():
        value = form.get(key, "").strip()
        if not value or key in status.locked or value == form.get(f"shown_{key}", "").strip():
            continue
        if value not in allowed:
            raise ControlRefused("settings_invalid")
        chosen[key] = value
    for key in OPTION_TEXTS:
        if key not in form or key in status.locked:
            continue
        value = text_of(key, form[key])
        if value == text_of(key, form.get(f"shown_{key}", "")):
            continue
        if not option_text(key, value):
            raise ControlRefused("settings_invalid")
        chosen[key] = value
    if chosen.get(COMMAND_BLOCKS) == "true" and not command_blocks:
        raise ControlRefused("settings_command_blocks")
    if not chosen:
        raise ControlRefused("settings_none")
    return chosen


def text_of(key: str, typed: str) -> str:
    """A free text option as typed, as it is sent and compared (motd_of; the others without the
    spaces around them, the SHA-1 in lower case)."""
    if key == "motd":
        return motd_of(typed)
    return typed.strip().lower() if key == "resource_pack_sha1" else typed.strip()


@dataclasses.dataclass(frozen=True)
class Option:
    """An options page's setting: its key, the values to choose from (() for a free text), the
    value the server has now (its server.properties, else the one asked for; "" not known), the
    one asked for that applies at the next start (None: none other; "" for a text: none), and
    whether the deployment sets it. The form starts from (and compares with) value: the one
    asked for while one is, so that sending the page again leaves it, and choosing the server's
    own takes it back."""

    key: str
    values: tuple[str, ...]
    current: str
    asked: str | None
    locked: bool

    @property
    def value(self) -> str:
        """The value the form starts from: the one asked for, else the server's."""
        return self.current if self.asked is None else self.asked


def options_of(status: Status, command_blocks: bool) -> list[tuple[str, list[Option]]]:
    """The options page's groups (OPTION_GROUPS) with their settings; with the server's
    server.properties reported, a setting it lacks (the server's version has none) left out.
    command_blocks: whether the person may switch command blocks on; else they are offered
    "false" alone (and the value the server has)."""
    observed = status.properties
    groups: list[tuple[str, list[Option]]] = []
    for group, keys in OPTION_GROUPS:
        shown: list[Option] = []
        for key in keys:
            if observed is not None and key not in observed:
                continue
            asked = status.settings.get(key, "")
            current = asked if observed is None else observed[key]
            values = OPTIONS.get(key, ())
            if key == COMMAND_BLOCKS and not command_blocks:
                values = ("false",)
            pending = asked if key in status.settings and asked != current else None
            start = current if pending is None else pending
            if values and start and start not in values:
                values = (start, *values)
            shown.append(Option(key, values, current, pending, key in status.locked))
        if shown:
            groups.append((group, shown))
    return groups


def motd_parts(value: str) -> list[list[tuple[str, str]]]:
    """A message of the day's lines for its preview: each line's runs of text with their
    formatting (the classes mc-<code> of the § codes in force: one colour, then bold, strikethrough,
    underlined and italic; §r resets, an obfuscated run is shown as it is)."""
    shown: list[list[tuple[str, str]]] = []
    for line in motd_lines(value):
        runs: list[tuple[str, str]] = []
        colour, styles = "", ""
        for index, piece in enumerate(re.split(r"(§[0-9a-fk-or])", line)):
            if index % 2:
                code = piece[1]
                if code in "0123456789abcdef":
                    colour, styles = code, ""
                elif code == "r":
                    colour, styles = "", ""
                elif code not in styles:
                    styles += code
            elif piece:
                runs.append((" ".join(f"mc-{code}" for code in colour + styles), piece))
        shown.append(runs)
    return shown


# The world backups.


def reason_of(name: str) -> str:
    """Why a backup was made, by its name: before a modpack switch (pack), an import, a restore,
    a maintainer's (manual, named or not), the world a restore by hand replaced (replaced), the
    server's last before its deletion (final), at a stop or as it went to sleep (stop, sleep), else
    other."""
    match = BACKUP_TIME.fullmatch(name)
    label = match.group(5) if match else ""
    label = "manual" if label.startswith("manual-") else label
    fixed = {"before-restore": "restore", **{key: key for key in ("manual", "final", "stop", "sleep", "replaced")}}
    if label in fixed:
        return fixed[label]
    if label.startswith("before-import-"):
        return "import"
    return "pack" if label.startswith("before-") else "other"


# A manual backup's name as asked for: up to 40 characters, no space at either end, no "..", no
# "." at the end (the archive's name would hold "..", which BACKUP refuses).
# No "_": the archive's name writes spaces as "_".
BACKUP_LABEL = re.compile(r"^(?!.*\.\.)[A-Za-z0-9.+()-](?:[A-Za-z0-9 .+()-]{0,38}[A-Za-z0-9+()-])?$")


def label_of(name: str) -> str:
    """A named manual backup's name (<time>-manual-<label>.tar.gz, its spaces written as _), ""
    for another backup."""
    match = BACKUP_TIME.fullmatch(name)
    label = match.group(5) if match else ""
    return label.removeprefix("manual-").replace("_", " ") if label.startswith("manual-") else ""


def list_backups(backups_dir: Path) -> list[Backup]:
    """The world backups (regular files of BACKUP's names; hidden ones, links and folders left
    out), the newest first; the time is the one in the name, else the file's."""
    found: list[Backup] = []
    try:
        with os.scandir(backups_dir) as entries:
            for entry in entries:
                if not BACKUP.fullmatch(entry.name) or not entry.is_file(follow_symlinks=False):
                    continue
                info = entry.stat(follow_symlinks=False)
                match = BACKUP_TIME.fullmatch(entry.name)
                when = (
                    f"{match.group(1)}T{match.group(2)}:{match.group(3)}:{match.group(4)}Z"
                    if match
                    else stamp(info.st_mtime)
                )
                found.append(Backup(entry.name, info.st_size, when, reason_of(entry.name), label_of(entry.name)))
    except OSError as error:
        raise Unreadable(f"{backups_dir}: {error.strerror}") from error
    return sorted(found, key=lambda backup: (backup.time, backup.name), reverse=True)
