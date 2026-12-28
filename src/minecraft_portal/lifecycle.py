"""The servers' lifecycle requests: the server-requests folder (SERVER_REQUESTS_DIR), shared with
the host's servers job, where the servers mode leaves one small request per action (create,
delete, undelete, grant, revoke, transfer, tier, title, duplicate). The host's servers-status reports each
request's state (servers.Lifecycle).

A request is <id>.json ("v": 1), written whole under a hidden name and linked into place, never
over another file (the host passes over hidden files). Nothing here creates, deletes or changes a
server: the host reads every request as untrusted, checks it again (names, people.json, its
registry) and does the work. There is no purge: a deleted server waits its grace period.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from . import packs
from .config import SERVER_NAME
from .control import ID, INCOMING, INSTANCE, SERVER, TIME, USER, new_id, request_ids, unfinished
from .imports import stamp, write_json
from .packs import PackRefused
from .security import read_object
from .servers import GAME_VERSION, LIFECYCLE_ACTIONS, TIERS, title_ok

# The software a new server may be made with (Paper and Purpur when the host offers them).
SOFTWARE = re.compile(r"^(vanilla|paper|purpur)$")

VERSION = 1
# The names no server may take (the deployment may add more, RESERVED_SERVERS):
# the portal's and the proxy's own, and words a page or Velocity's configuration uses.
RESERVED = frozenset(
    {
        "www",
        "mail",
        "api",
        "admin",
        "portal",
        "proxy",
        "velocity",
        "apps",
        "minecraft",
        "status",
        "voice",
        "map",
        "files",
        "server",
        "servers",
        "new",
        "create",
        "deleted",
        "static",
        "s",
        "try",
        "default",
        "config",
    }
)
# Requests not finished at most (of every server: one folder), and a request's size at most.
WAITING_MAX = 5
REQUEST_MAX = 4096
# Each action's fields besides v, id, action, by and created: (name, required).
FIELDS: dict[str, tuple[tuple[str, bool], ...]] = {
    "create": (
        ("server", True),
        ("title", True),
        ("tier", True),
        ("pack_from", False),
        ("pack_from_instance", False),
        ("software", False),
        ("version", False),
    ),
    "delete": (("server", True), ("instance", True), ("confirm", True)),
    "undelete": (("server", True), ("instance", True)),
    "grant": (("server", True), ("instance", True), ("person", True)),
    "revoke": (("server", True), ("instance", True), ("person", True)),
    "transfer": (("server", True), ("instance", True), ("person", True)),
    "tier": (("server", True), ("instance", True), ("tier", True)),
    "title": (("server", True), ("instance", True), ("title", True)),
    # A new server (name, title) made as a copy of the server, its world and all (the host's).
    "duplicate": (("server", True), ("instance", True), ("name", True), ("title", True)),
}


class LifecycleRefused(PackRefused):
    """A lifecycle request turned down; the message is a message key (ui.MESSAGES)."""


def name_problem(name: str, taken: set[str], reserved: frozenset[str]) -> str:
    """Why a new server may not take the name ("" when it may): name_invalid (not 3 to 20 of
    [a-z0-9-], a letter first, no "-" last, no "--"), name_reserved (RESERVED, reserved), name_taken
    (a server's, a deleted one's in its grace period, or one asked for: taken)."""
    if not SERVER_NAME.fullmatch(name):
        return "name_invalid"
    if name in RESERVED or name in reserved:
        return "name_reserved"
    if name in taken:
        return "name_taken"
    return ""


# Each field's form (title and confirm are checked apart).
PATTERNS: dict[str, re.Pattern[str]] = {
    "id": ID,
    "by": USER,
    "created": TIME,
    "server": SERVER,
    "instance": INSTANCE,
    "pack_from": SERVER,
    "name": SERVER,
    "pack_from_instance": INSTANCE,
    "person": USER,
    "tier": TIERS,
    # A new server's software and Minecraft version (vanilla: one servers-status offers).
    "software": SOFTWARE,
    "version": GAME_VERSION,
}


def field_ok(request: dict[str, Any], name: str) -> bool:
    """Whether a request's field (not v, nor action) is a string of its form."""
    value = request.get(name)
    if not isinstance(value, str):
        return False
    if name == "title":
        return title_ok(value)
    if name == "confirm":
        return value == request.get("server")
    return PATTERNS[name].fullmatch(value) is not None


def valid(request: dict[str, Any]) -> bool:
    """Whether a request is one this release writes: its fields, each of its form, and no other."""
    action, version = request.get("action"), request.get("v")
    if action not in LIFECYCLE_ACTIONS or not (
        isinstance(version, int) and not isinstance(version, bool) and version == VERSION
    ):
        return False
    fields = dict(FIELDS[str(action)])
    if not set(request) <= {"v", "id", "action", "by", "created", *fields}:
        return False
    if any(name not in request for name in ("id", "by", "created")):
        return False
    if any(required and name not in request for name, required in fields.items()):
        return False
    # Paired fields both or neither; a software never beside a modpack to copy (it brings its own).
    pairs = (("pack_from", "pack_from_instance"), ("software", "version"))
    if any((first in request) != (second in request) for first, second in pairs) or (
        "software" in request and "pack_from" in request
    ):
        return False
    return all(field_ok(request, name) for name in request if name not in ("v", "action"))


def list_requests(folder: Path) -> list[dict[str, Any]]:
    """Every request in the folder as written here (hidden ones, links and others left out),
    oldest first; Unreadable when the folder cannot be read."""
    found: list[dict[str, Any]] = []
    for request_id in request_ids(folder):
        request = read_object(folder / f"{request_id}.json", REQUEST_MAX)
        if request is not None and request.get("id") == request_id and valid(request):
            found.append(request)
    return found


def names_asked(requests: list[dict[str, Any]], states: dict[str, str]) -> set[str]:
    """The names a creation, an undeletion or a duplicate not finished yet asks for."""
    pending = unfinished(requests, states)
    asked = {str(r["server"]) for r in pending if r["action"] in ("create", "undelete")}
    return asked | {str(r["name"]) for r in pending if r["action"] == "duplicate"}


def key_of(request: dict[str, Any]) -> tuple[str, str, str]:
    """What makes two requests the same: the action, the server, the person (grants and the like)."""
    return str(request["action"]), str(request.get("server", "")), str(request.get("person", ""))


def write_request(folder: Path, fields: dict[str, str], states: dict[str, str], now: float) -> str:
    """Leaves a request for the host (v, id, the fields given, created) and returns its id.
    LifecycleRefused("servers_waiting") while WAITING_MAX are not finished, ("request_waiting")
    while the same one waits; ValueError for fields not as valid() wants them (the callers check
    each before). The caller holds the folder's lock (packs.locked)."""
    request_id = new_id(now)
    data: dict[str, Any] = {"v": VERSION, "id": request_id, **fields, "created": stamp(now)}
    if not valid(data) or len(json.dumps(data, indent=1)) + 1 > REQUEST_MAX:
        raise ValueError(f"not a lifecycle request: {sorted(data)}")
    packs.remove_stale(folder, now, INCOMING)
    pending = unfinished(list_requests(folder), states)
    if len(pending) >= WAITING_MAX:
        raise LifecycleRefused("servers_waiting")
    if any(key_of(request) == key_of(data) for request in pending):
        raise LifecycleRefused("request_waiting")
    handle = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        write_json(folder, handle, f"{request_id}.json", data)
        os.fsync(handle)
    finally:
        os.close(handle)
    return request_id
