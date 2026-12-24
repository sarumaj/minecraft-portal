"""The host side of the file contract: minecraft-whitelist's reading of requests.json and
decisions.json, copied verbatim from the HomeLab role (roles/minecraft/files/minecraft_whitelist.py,
MIT), so the files the portal writes are checked as the host reads them. When the host's script
changes, copy its functions here again."""

# pylint: disable=missing-function-docstring,duplicate-code
# pyright: reportUnusedVariable=false

from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path
from typing import Any, cast

Json = dict[str, Any]
NAME = re.compile(r"^[A-Za-z0-9_]{3,16}$")
ID = re.compile(r"^[0-9a-f]{16}$")
USER = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
ACCOUNT = re.compile(r"^[0-9a-f]{32}$")
ADDRESS = re.compile(r"^[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+$")
MAX_BYTES = 2_000_000
# The decisions: from which states each may be taken, and the state it leaves.
DECISIONS = {
    "approve": ({"pending", "denied"}, "approved"),
    "deny": ({"pending"}, "denied"),
    "remove": ({"approved"}, "removed"),
}


class Untrusted(Exception):
    """A file from a container that is not what it should be."""


def read_untrusted(path: Path) -> Any:
    """A container's JSON file: None while it is missing; Untrusted when it is a link, no
    regular file, larger than MAX_BYTES or no JSON."""
    try:
        handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        return None
    except OSError as error:
        raise Untrusted(f"{path}: {error}") from error
    with os.fdopen(handle, "rb") as file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise Untrusted(f"{path} is no regular file")
        data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise Untrusted(f"{path} is larger than {MAX_BYTES} bytes")
    try:
        return json.loads(data)
    except ValueError as error:
        raise Untrusted(f"{path} is no JSON: {error}") from error


def entries(data: Any, path: Path) -> list[Json]:
    """The file's JSON list of objects (none while the file is missing); Untrusted otherwise."""
    if data is None:
        return []
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in cast(list[Any], data)):
        raise Untrusted(f"{path} is no list of entries")
    return [cast(Json, item) for item in cast(list[Any], data)]


def valid_requests(data: Any, path: Path) -> list[Json]:
    """The requests, each as the family's page writes it, no id twice; Untrusted when one is
    not (nothing is passed over silently: a request left out would take a name off)."""
    found: list[Json] = []
    for entry in entries(data, path):
        if not (
            ID.fullmatch(str(entry.get("id", "")))
            and NAME.fullmatch(str(entry.get("name", "")))
            and entry.get("kind") in ("self", "friend")
            and USER.fullmatch(str(entry.get("requested_by", "")))
            and STAMP.fullmatch(str(entry.get("created", "")))
            and isinstance(entry.get("note", ""), str)
        ):
            raise Untrusted(f"{path} has an entry the page does not write: {str(entry)[:200]}")
        note = " ".join(str(entry.get("note", "")).split())[:200]
        found.append(
            {key: str(entry[key]) for key in ("id", "name", "kind", "requested_by", "created")} | {"note": note}
        )
    if len({request["id"] for request in found}) != len(found):
        raise Untrusted(f"{path} has a request id twice")
    return found


def valid_decisions(data: Any, path: Path) -> list[Json]:
    """The decisions, each as the maintainers' page writes it; Untrusted when one is not (a
    removal left out would let a name in again)."""
    found: list[Json] = []
    for entry in entries(data, path):
        if not (
            ID.fullmatch(str(entry.get("id", "")))
            and NAME.fullmatch(str(entry.get("name", "")))
            and entry.get("action") in DECISIONS
            and USER.fullmatch(str(entry.get("by", "")))
            and STAMP.fullmatch(str(entry.get("at", "")))
        ):
            raise Untrusted(f"{path} has an entry the page does not write: {str(entry)[:200]}")
        found.append({key: str(entry[key]) for key in ("id", "name", "action", "by", "at")})
    return found


def request_states(requests: list[Json], decisions: list[Json]) -> list[Json]:
    """Each request with its state and history: pending, then every decision on it in order
    that its state allows and that names the request's name, the one the maintainer saw (as the
    pages count them)."""
    states: list[Json] = []
    by_id: dict[str, Json] = {}
    for request in requests:
        state = dict(request) | {
            "status": "pending",
            "history": [{"at": request["created"], "by": request["requested_by"], "action": "requested"}],
        }
        states.append(state)
        by_id[request["id"]] = state
    for decision in decisions:
        state = by_id.get(decision["id"])
        allowed, result = DECISIONS[decision["action"]]
        if state is not None and state["status"] in allowed and decision["name"] == state["name"]:
            state["status"] = result
            state["history"].append({key: decision[key] for key in ("at", "by", "action")})
    return states


def whitelist(inventory: list[str], states: list[Json]) -> list[str]:
    """The inventory's names, then the approved requests' in their order, each name once
    (Minecraft's names are case-insensitive), valid names only."""
    names: list[str] = []
    seen: set[str] = set()
    approved = [state["name"] for state in states if state["status"] == "approved"]
    for name in [*inventory, *approved]:
        if NAME.fullmatch(name) and name.casefold() not in seen:
            seen.add(name.casefold())
            names.append(name)
    return names
