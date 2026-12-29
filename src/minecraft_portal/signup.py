"""The sign-up's data: requests (written by the view mode alone) and decisions (written by the
decide mode alone), as the host's whitelist job reads them (README.md, File contracts).

A request's state is its decisions applied in order (request_states): pending, then each
decision its state allows and that names the request's name (the one the maintainer saw).
"""

from __future__ import annotations

import contextlib
import datetime
import fcntl
import json
import os
import re
import secrets
import tempfile
from collections.abc import Callable, Generator
from pathlib import Path
from typing import Any, cast

from .security import Unreadable, read_capped

Json = dict[str, Any]
# As the whitelist job checks the entries: a file with one entry that does not match is
# refused whole there, so nothing is written that would not match.
NAME = re.compile(r"^[A-Za-z0-9_]{3,16}$")
USER = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
NOTE_MAX = 200
# What is read of a file at most (the whitelist job reads 2 MB), and the size a file written
# here may grow to.
FILE_MAX = 2_000_000
OWN_MAX = 1_500_000
# The decisions: from which states each may be taken, and the state it leaves.
DECISIONS = {
    "approve": (frozenset({"pending", "denied"}), "approved"),
    "deny": (frozenset({"pending"}), "denied"),
    "remove": (frozenset({"approved"}), "removed"),
}
STATES = ("pending", "approved", "denied", "removed")


class Refused(Exception):
    """A change turned down; the message is a message key (ui.MESSAGES)."""


def stamp(now: float) -> str:
    """A UTC time as the files keep it."""
    return datetime.datetime.fromtimestamp(now, datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_note(text: str) -> str:
    """The note on one line, without control characters; Refused when too long."""
    note = " ".join("".join(char if char.isprintable() else " " for char in text).split())
    if len(note) > NOTE_MAX:
        raise Refused("note")
    return note


def valid_name(name: str) -> str:
    """The Minecraft name as given; Refused unless it is one."""
    if not NAME.fullmatch(name):
        raise Refused("name")
    return name


def valid_user(user: str) -> str:
    """The person's name as the files may hold it; Refused otherwise (the whitelist job would
    refuse the whole file)."""
    if not USER.fullmatch(user):
        raise Refused("user")
    return user


def request_states(requests: list[Json], decisions: list[Json]) -> list[Json]:
    """Each request with its state ("status") and history, in the requests' order."""
    states: list[Json] = []
    by_id: dict[str, Json] = {}
    for request in requests:
        state = dict(request) | {
            "status": "pending",
            "history": [
                {
                    "at": str(request.get("created", "")),
                    "by": str(request.get("requested_by", "")),
                    "action": "requested",
                }
            ],
        }
        states.append(state)
        by_id[str(request.get("id", ""))] = state
    for decision in decisions:
        state = by_id.get(str(decision.get("id", "")))
        allowed, result = DECISIONS.get(str(decision.get("action", "")), (frozenset[str](), ""))
        if state is not None and state["status"] in allowed and str(decision.get("name", "")) == state.get("name"):
            state["status"] = result
            state["history"].append({key: str(decision.get(key, "")) for key in ("at", "by", "action")})
    return states


def active(state: Json) -> bool:
    """Whether a request holds its name (waiting or let in)."""
    return state["status"] in ("pending", "approved")


def add_request(  # pylint: disable=too-many-arguments,too-many-locals  # what a request is made of
    requests: list[Json],
    states: list[Json],
    *,
    user: str,
    email: str,
    email_verified: bool = False,
    kind: str,
    name: str,
    note: str,
    reserved: frozenset[str],
    max_friends: int,
    max_per_day: int,
    now: float,
    instance: str,
) -> Json:
    """A new request appended to requests (states: every request with its state); Refused when
    a limit says no: one pending request of one's own, max_friends pending for friends,
    max_per_day a day, and no name another request holds or RESERVED lets in. It names the
    server's instance (the requests are its folder's). email is the requester's address ("" for
    none), email_verified whether the portal verified it (a local account's, by its link): the
    host mails a local account's requester at it only then."""
    user = valid_user(user)
    name = valid_name(name)
    if kind not in ("self", "friend"):
        raise Refused("unknown")
    note = clean_note(note) if kind == "friend" else ""
    taken = {item.casefold() for item in reserved} | {str(s["name"]).casefold() for s in states if active(s)}
    if name.casefold() in taken:
        raise Refused("taken")
    mine = [s for s in states if s.get("requested_by") == user]
    pending = [s for s in mine if s["status"] == "pending"]
    if kind == "self" and any(s.get("kind") == "self" for s in pending):
        raise Refused("own")
    if kind == "friend" and sum(s.get("kind") == "friend" for s in pending) >= max_friends:
        raise Refused("friends")
    day_ago = stamp(now - 86400)
    if sum(str(s.get("created", "")) > day_ago for s in mine) >= max_per_day:
        raise Refused("day")
    address = email if len(email) <= 254 and email.isprintable() else ""
    request = {
        "id": secrets.token_hex(8),
        "name": name,
        "kind": kind,
        "note": note,
        "requested_by": user,
        "requested_by_email": address,
        "requested_by_email_verified": email_verified and bool(address),
        "created": stamp(now),
        "instance": instance,
    }
    requests.append(request)
    return request


def add_direct(  # pylint: disable=too-many-arguments  # what a request is made of
    requests: list[Json],
    states: list[Json],
    *,
    request_id: str,
    user: str,
    name: str,
    reserved: frozenset[str],
    now: float,
    instance: str,
) -> Json:
    """A name a manager lets in at once, as a request for a friend with the id the page gave
    (16 hex, no request's yet), appended to requests: the decide mode approves it next. Refused
    for no such id (unknown) or one in use (stale), or a name another request holds or RESERVED
    lets in (taken); none of the family's limits."""
    user = valid_user(user)
    name = valid_name(name)
    if not re.fullmatch(r"[0-9a-f]{16}", request_id):
        raise Refused("unknown")
    if any(item.get("id") == request_id for item in requests):
        raise Refused("stale")
    taken = {item.casefold() for item in reserved} | {str(s["name"]).casefold() for s in states if active(s)}
    if name.casefold() in taken:
        raise Refused("taken")
    request = {
        "id": request_id,
        "name": name,
        "kind": "friend",
        "note": "",
        "requested_by": user,
        "requested_by_email": "",
        "requested_by_email_verified": False,
        "created": stamp(now),
        "instance": instance,
    }
    requests.append(request)
    return request


def decide(  # pylint: disable=too-many-arguments,too-many-positional-arguments  # a decision's parts
    decisions: list[Json],
    states: list[Json],
    request_id: str,
    name: str,
    action: str,
    user: str,
    now: float,
    instance: str,
) -> Json:
    """A decision appended to decisions, with who made it and the name the maintainer saw;
    Refused when the request is unknown, has another name now, or its state does not allow the
    decision, or when an approval would let a name in twice."""
    user = valid_user(user)
    state = next((s for s in states if s.get("id") == request_id), None)
    if state is None or action not in DECISIONS:
        raise Refused("unknown")
    if state["name"] != name:
        raise Refused("changed")
    allowed, _ = DECISIONS[action]
    if state["status"] not in allowed:
        raise Refused("state")
    if action == "approve" and any(
        s is not state and active(s) and str(s["name"]).casefold() == str(state["name"]).casefold() for s in states
    ):
        raise Refused("taken")
    decision = {
        "id": request_id,
        "name": state["name"],
        "action": action,
        "by": user,
        "at": stamp(now),
        "instance": instance,
    }
    decisions.append(decision)
    return decision


def read_list(path: Path) -> list[Json]:
    """A JSON list of objects, none while the file is missing; Unreadable when it is a link, no
    regular file, larger than FILE_MAX or not such a list (the other mode's file comes from
    another container)."""
    data = read_capped(path, FILE_MAX)
    if data is None:
        return []
    try:
        items: Any = json.loads(data)
    except (ValueError, RecursionError) as error:
        raise Unreadable(f"{path} is no JSON") from error
    if not isinstance(items, list):
        raise Unreadable(f"{path} is no list")
    entries = cast(list[Any], items)
    if not all(isinstance(entry, dict) for entry in entries):
        raise Unreadable(f"{path} holds something else than entries")
    return [cast(Json, entry) for entry in entries]


ID = re.compile(r"^[0-9a-f]{16}$")
INSTANCE = re.compile(r"^[0-9a-f]{32}$")
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def matches(pattern: re.Pattern[str], value: Any) -> bool:
    """Whether the value is a string the pattern matches whole."""
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def read_requests(path: Path) -> list[Json]:
    """The requests, each as the whitelist job accepts it (no id twice); Unreadable when one
    is not, as the whitelist job refuses such a file whole."""
    entries = read_list(path)
    for entry in entries:
        if not (
            matches(ID, entry.get("id"))
            and matches(NAME, entry.get("name"))
            and entry.get("kind") in ("self", "friend")
            and matches(USER, entry.get("requested_by"))
            and matches(STAMP, entry.get("created"))
            and isinstance(entry.get("note", ""), str)
            and isinstance(entry.get("requested_by_email_verified", False), bool)
            and matches(INSTANCE, entry.get("instance", "0" * 32))
        ):
            raise Unreadable(f"{path} has an entry that is no request")
    if len({entry["id"] for entry in entries}) != len(entries):
        raise Unreadable(f"{path} has a request id twice")
    return entries


def read_decisions(path: Path) -> list[Json]:
    """The decisions, each as the whitelist job accepts it; Unreadable when one is not."""
    entries = read_list(path)
    for entry in entries:
        if not (
            matches(ID, entry.get("id"))
            and matches(NAME, entry.get("name"))
            and isinstance(entry.get("action"), str)
            and entry["action"] in DECISIONS
            and matches(USER, entry.get("by"))
            and matches(STAMP, entry.get("at"))
            and matches(INSTANCE, entry.get("instance", "0" * 32))
        ):
            raise Unreadable(f"{path} has an entry that is no decision")
    return entries


class Store:  # pylint: disable=too-few-public-methods  # a file and its lock
    """A file this mode writes: read and written under a lock (a file beside it), written beside
    it first and then renamed, so a reader sees the old or the new list whole."""

    def __init__(self, path: Path, reader: Callable[[Path], list[Json]]) -> None:
        self.path = path
        self.reader = reader
        self.lock = path.with_name(f".{path.name}.lock")

    @contextlib.contextmanager
    def changing(self) -> Generator[list[Json]]:
        """The entries to change; saved when the block ends without an error."""
        try:
            handle = os.open(self.lock, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        except OSError as error:
            # The server's folder is the host's to make: missing, the sign-ups wait for it.
            raise Unreadable(f"{self.lock}: {error.strerror}") from error
        with os.fdopen(handle, "w", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            entries = self.reader(self.path)
            yield entries
            text = json.dumps(entries, indent=1)
            if len(text.encode()) > OWN_MAX:
                raise Refused("full")
            fd, name = tempfile.mkstemp(dir=self.path.parent, prefix=f".{self.path.name}.")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as new:
                    new.write(text)
                    new.flush()
                    os.fsync(new.fileno())
                os.chmod(name, 0o640)
                os.replace(name, self.path)
            except BaseException:
                with contextlib.suppress(OSError):
                    os.unlink(name)
                raise
