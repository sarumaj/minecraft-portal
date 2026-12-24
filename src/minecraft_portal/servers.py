"""The servers the portal shows and who may do what on each: the host's servers-status
(SERVERS_STATUS_FILE, minecraft-servers', read only) and the role's people.json (PEOPLE_FILE,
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
from .security import Unreadable, read_capped

# The contracts' version this release reads (README.md, File contracts): another one is a host
# (or role) newer or older than the portal, answered 503 "update pending" until both match.
VERSION = 1
# A server id as the control contract has it (the host makes them stricter: 3 to 20 characters).
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
INSTANCE = re.compile(r"^[0-9a-f]{32}$")
STATES = ("creating", "active", "deleting", "failed")
TIERS = re.compile(r"^[a-z][a-z0-9-]{0,15}$")
ADDRESS = re.compile(r"^(?=.{1,253}$)[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$")
# A title's characters besides letters and digits (the host's own check is the same).
TITLE_MARKS = frozenset(" .,!?'()+&:-")
STATUS_MAX = 1_000_000
PEOPLE_MAX = 1_000_000
# A status not refreshed for this long makes the portal read-only (the host's job may be stuck),
# and one ahead of the portal's clock by more than FUTURE_SECONDS too (no time the host wrote).
STALE_SECONDS = 300
FUTURE_SECONDS = 60
# The server whose sign-ups the inventory's names (RESERVED) belong to (owner decision 3).
MAIN = "main"


class UpdatePending(Exception):
    """A host's file of a contract version this release does not read."""


def title_ok(value: str) -> bool:
    """Whether a server's title is one the host writes: 1 to 40 letters, digits and TITLE_MARKS."""
    return 1 <= len(value) <= 40 and all(char.isalnum() or char in TITLE_MARKS for char in value)


@dataclasses.dataclass(frozen=True)
class Server:  # pylint: disable=too-many-instance-attributes  # the host's entry, field by field
    """A server as the host reports it."""

    id: str
    instance: str = ""
    title: str = ""
    address: str = ""
    state: str = "active"
    tier: str = ""
    owner: str = ""
    managers: tuple[str, ...] = ()
    stale_grants: tuple[str, ...] = ()

    @property
    def active(self) -> bool:
        """Whether requests may be made for it (not being made, deleted, nor failed)."""
        return self.state == "active"

    def href(self, page: str = "") -> str:
        """A page of the server: "" its server page, else packs, join, import or backups."""
        return f"/s/{self.id}/{page}"


@dataclasses.dataclass(frozen=True)
class Servers:
    """Every server the host reports, in the status's order with main first, and whether the
    portal may write (a fresh status: not missing, not older than STALE_SECONDS)."""

    servers: tuple[Server, ...] = ()
    running: str = ""
    updated: str = ""
    fresh: bool = False

    def get(self, server_id: str) -> Server | None:
        """The server of this id, None when there is none."""
        return next((server for server in self.servers if server.id == server_id), None)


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
    running = section(data, "running").get("server")
    updated = text(data.get("updated"), TIME)
    return Servers(
        servers=tuple(found),
        running=running if isinstance(running, str) and any(server.id == running for server in found) else "",
        updated=updated,
        fresh=bool(updated) and -FUTURE_SECONDS <= now - parse_time(updated) <= STALE_SECONDS,
    )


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
    """A server's entry, checked; None without a valid instance or state."""
    instance, state = value.get("instance"), value.get("state")
    if not (isinstance(instance, str) and INSTANCE.fullmatch(instance) and state in STATES):
        return None
    title = value.get("title")
    owner = text(value.get("owner"), USER)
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
    )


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
    """The role's people.json, every field checked; None while it is missing (then only the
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


@dataclasses.dataclass(frozen=True)
class Role:
    """What a person is on a server: a maintainer (every server; the owner is one too), a
    manager (granted on this one), a player (the family), or none of these."""

    member: bool = False
    family: bool = False
    maintainer: bool = False
    owner: bool = False
    manager: bool = False

    @property
    def manages(self) -> bool:
        """Whether the person runs the server: starts, stops, settings, players, sign-up
        decisions, backups and restores (not packs, nor imports: maintainers only)."""
        return self.maintainer or self.manager

    @property
    def name(self) -> str:
        """The role's text key suffix: owner, maintainer, manager, player, or ""."""
        for key, held in (("owner", self.owner), ("maintainer", self.maintainer), ("manager", self.manager)):
            if held:
                return key
        return "player" if self.member else ""


def in_people(people: dict[str, Person] | None, user: str, group: str) -> bool:
    """Whether people.json has the person in the group (True while people.json is missing:
    the proxy's headers decide then)."""
    return people is None or group in people.get(user, Person()).groups


# pylint: disable-next=too-many-arguments  # a person's sources: headers, registry, people.json
def role_of(
    server: Server,
    user: str,
    *,
    family: bool,
    maintainer: bool,
    people: dict[str, Person] | None,
    groups: tuple[str, str],
) -> Role:
    """The person's role on the server: the groups by the proxy's headers (family, maintainer);
    the owner while still a maintainer, a manager while still in the family (by the headers and
    by people.json, groups = (family group, maintainer group)), unless the host flags the grant
    as stale."""
    family_group, maintainer_group = groups
    owner = maintainer and server.owner == user and in_people(people, user, maintainer_group)
    manager = (
        family and user in server.managers and user not in server.stale_grants and in_people(people, user, family_group)
    )
    return Role(member=family or maintainer, family=family, maintainer=maintainer, owner=owner, manager=manager)


def owner_shown(server: Server, people: dict[str, Person] | None, maintainer_group: str) -> str:
    """The owner the pages name: "" when there is none, or they are no maintainer any more."""
    if not server.owner or not in_people(people, server.owner, maintainer_group):
        return ""
    return server.owner


def whitelisted(
    user: str, server: Server, states: list[dict[str, Any]], people: dict[str, Person] | None, reserved: frozenset[str]
) -> bool:
    """Whether the person is on the server's whitelist (owner decision 4: they may start it): a
    sign-up of their own approved there, or one of their Minecraft names (people.json) approved
    there or among the inventory's names (reserved: main's alone). Only the sign-ups of the
    server's instance count (one written before instances: main's of 0.4)."""
    approved = [
        state
        for state in states
        if state.get("status") == "approved" and state.get("instance", server.instance) == server.instance
    ]
    if any(state.get("kind") == "self" and state.get("requested_by") == user for state in approved):
        return True
    own = {name.casefold() for name in (people or {}).get(user, Person()).minecraft}
    allowed = {str(state.get("name", "")).casefold() for state in approved} | {name.casefold() for name in reserved}
    return bool(own & allowed)
