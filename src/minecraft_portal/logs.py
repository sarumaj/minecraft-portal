"""The servers' logs as the host hands them over (SERVER_LOGS_DIR, read only): files it writes per
server, already redacted, which the pages show to those who may read a server's log (the
server.log permission: its admins, owner and managers).

- ``<id>/latest.json``: the tail of the server's output (its last LATEST_LINES lines), rewritten
  every few seconds while it runs: ``{"v": 1, "instance": "<32 hex>", "updated": "<UTC time>",
  "running": true, "started": "<UTC time>", "lines": ["…"]}``.
- ``<id>/live-<instance>.log``: the same lines as they come, appended (live.md), rotated to
  ``.1`` at LIVE_ROTATE: the log page's lines when it is there, and the live mode's stream of them.
- ``<id>/failure.json``: the lines around a failure (the server's log or its crash report), beside
  the control status's result of that failure (the same ``finished_at``):
  ``{"v": 1, "finished_at": "<UTC time>", "source": "log|crash_report", "lines": ["…"]}``.

Nothing here trusts the host beyond its checks: a file of at most FILE_MAX, at most LINES_MAX
lines of at most LINE_MAX characters each (longer ones cut), control characters dropped, and every
line redacted once more (redact): the host's redaction is the rule, this one a second net.
"""

from __future__ import annotations

import dataclasses
import ipaddress
import json
import os
import re
from pathlib import Path
from typing import Any, BinaryIO, cast

from .packs import open_listed
from .progress import valid_time
from .security import Unreadable, read_capped, read_object

FAILURE = "failure.json"
FILE_MAX = 256 * 1024
LINES_MAX = 200
LATEST = "latest.json"
LATEST_MAX = 512 * 1024
LATEST_LINES = 500
LINE_MAX = 500
SOURCES = ("log", "crash_report")
HIDDEN = "<hidden>"
# What a log line may hold that nobody should read on a page: addresses (candidates checked by
# ipaddress: v6 first, so a mapped v4 goes whole), mail addresses, secrets given by name
# (password=…, "access_token": "…", Authorization: …), bearer and basic credentials, and long
# runs of key-like characters with letters and digits (a Java class name has no digits).
IPV6 = re.compile(r"\[?[0-9A-Fa-f:]*:[0-9A-Fa-f:]*:[0-9A-Fa-f:.]*\]?")
IPV4 = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?!\w|\.\d)")
EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+")
SECRET_NAME = r"[\w.-]*?(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|authorization|credential)[\w.-]*"
NAMED_SECRET = re.compile(
    rf"(?i)(?<![\w.-])(\"?{SECRET_NAME}\"?)(\s*[=:]\s*)(\"(?:[^\"\\]|\\.)*\"?|'(?:[^'\\]|\\.)*'?|\S+)"
)
CREDENTIAL = re.compile(r"(?i)\b(bearer|basic)\s+\S+")
KEY_LIKE = re.compile(r"[A-Za-z0-9+=_]{32,}")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
# How a line reads in Minecraft's log ("[10:15:30] [Server thread/ERROR]: …"), and a stack trace.
ERROR = re.compile(r"/(?:ERROR|FATAL)\]|\b(?:ERROR|FATAL|SEVERE)\b|Exception\b|^Caused by:|^\s+at |^\s*\.\.\. \d+ more")
WARN = re.compile(r"/WARN\]|\bWARN(?:ING)?\b")


@dataclasses.dataclass(frozen=True)
class Line:
    """A log line as a page shows it: its number in the excerpt (from 1), its text (redacted) and
    how it reads: error, warn or "" (plain)."""

    number: int
    text: str
    level: str = ""


@dataclasses.dataclass(frozen=True)
class Excerpt:
    """The lines around a failure, where they come from (log, crash_report) and the failure's end."""

    finished_at: str
    source: str
    lines: tuple[Line, ...]


def redact(text: str) -> str:
    """A log line without what nobody should read on a page (the module's list)."""
    text = CREDENTIAL.sub(lambda match: f"{match.group(1)} {HIDDEN}", text)
    text = NAMED_SECRET.sub(lambda match: f"{match.group(1)}{match.group(2)}{HIDDEN}", text)
    text = EMAIL.sub("<email>", text)
    text = IPV6.sub(lambda match: "<ip>" if address(match.group(0), 6) else match.group(0), text)
    text = IPV4.sub(lambda match: "<ip>" if address(match.group(0), 4) else match.group(0), text)
    return KEY_LIKE.sub(lambda match: HIDDEN if key_like(match.group(0)) else match.group(0), text)


def address(candidate: str, version: int) -> bool:
    """Whether a candidate is an IP address of the version (v6 in brackets or not, a zone or a
    trailing colon of a log's punctuation left aside)."""
    text = candidate.strip("[]").split("%")[0]
    if version == 6 and (text.count(":") < 2 or not any(char.isalnum() for char in text)):
        return False
    for tried in (text, text.rstrip(":.")):
        try:
            return ipaddress.ip_address(tried).version == version
        except ValueError:
            continue
    return False


def key_like(run: str) -> bool:
    """Whether a long run of key characters looks like a key: letters and digits both."""
    return any(char.isdigit() for char in run) and any(char.isalpha() for char in run)


def level_of(text: str) -> str:
    """How a line reads: error, warn or ""."""
    if ERROR.search(text):
        return "error"
    return "warn" if WARN.search(text) else ""


def lines_of(value: Any, most: int = LINES_MAX, newest: bool = False) -> tuple[Line, ...]:
    """The strings of a list as lines (others left out), cleaned and redacted, at most most: the
    first ones, or (newest) the last ones."""
    if not isinstance(value, list) or most <= 0:
        return ()
    found: list[Line] = []
    items = cast(list[Any], value)
    window = items[-2 * most :] if newest else items[: 2 * most]
    strings = [item for item in window if isinstance(item, str)]
    for item in strings[-most:] if newest else strings[:most]:
        # A lone surrogate (JSON may escape one) would not encode: replaced.
        clean = item.encode("utf-8", "replace").decode("utf-8")
        text = redact(CONTROL.sub("", clean.replace("\t", "    "))[:LINE_MAX])
        found.append(Line(len(found) + 1, text, level_of(text)))
    return tuple(found)


def read_failure(  # pylint: disable=too-many-return-statements  # one per check
    folder: Path | None, finished_at: str
) -> Excerpt | None:
    """The host's excerpt of the failure that ended at finished_at (its result's), None when there
    is none for it (no folder, no file, another failure's, not as described)."""
    if folder is None or not finished_at:
        return None
    try:
        data = read_capped(folder / FAILURE, FILE_MAX)
    except Unreadable:
        return None
    if data is None:
        return None
    try:
        found: Any = json.loads(data)
    except ValueError, RecursionError:
        return None
    if not isinstance(found, dict):
        return None
    fields = cast(dict[str, Any], found)
    ended = fields.get("finished_at")
    if fields.get("v") != 1 or not valid_time(ended) or ended != finished_at:
        return None
    lines = lines_of(fields.get("lines"))
    source = fields.get("source")
    return Excerpt(str(ended), source if source in SOURCES else "log", lines) if lines else None


@dataclasses.dataclass(frozen=True)
class Tail:
    """The host's tail of a server's output: when it was written, whether the server ran then,
    since when ("" not known) and its last lines, oldest first."""

    updated: str
    running: bool
    started: str
    lines: tuple[Line, ...]

    def problems(self) -> tuple[Line, ...]:
        """The errors and warnings alone (their numbers kept)."""
        return tuple(line for line in self.lines if line.level)

    def text(self) -> str:
        """The lines as a text file, one per line."""
        return "".join(f"{line.text}\n" for line in self.lines)


def read_latest(folder: Path | None, instance: str) -> Tail | None:
    """The host's tail of the server's output (LATEST), None when there is none of this instance
    (no folder or file, not as described)."""
    fields = None if folder is None else read_object(folder / LATEST, LATEST_MAX)
    if fields is None:
        return None
    updated, started, version = fields.get("updated"), fields.get("started"), fields.get("v")
    one = isinstance(version, int) and not isinstance(version, bool) and version == 1
    if not one or fields.get("instance") != instance or not valid_time(updated):
        return None
    return Tail(
        str(updated),
        fields.get("running") is True,
        str(started) if valid_time(started) else "",
        lines_of(fields.get("lines"), LATEST_LINES, newest=True),
    )


# The host's append-only tail of a server's output (live.md): the redacted lines as they come,
# one per line, in live-<instance>.log; at LIVE_ROTATE bytes the host renames it to .1 (one kept)
# and begins anew. A position in it is "<inode in hex>.<offset>" (an event's id on /live).
LIVE_ROTATE = 1024 * 1024
LIVE_READ = 256 * 1024
POSITION = re.compile(r"^([0-9a-f]{1,16})\.(\d{1,12})$")


@dataclasses.dataclass(frozen=True)
class Position:
    """Where a reader of the append-only tail is: the file's inode and the offset after the last
    whole line read."""

    inode: int
    offset: int

    def __str__(self) -> str:
        return f"{self.inode:x}.{self.offset}"


def parse_position(text: str) -> Position | None:
    """A position as an event's id names it, None for anything else."""
    match = POSITION.fullmatch(text)
    return None if match is None else Position(int(match.group(1), 16), int(match.group(2)))


def live_name(instance: str) -> str:
    """The append-only tail's name for an instance (32 hex digits, checked by the callers)."""
    return f"live-{instance}.log"


def open_live(folder: Path, name: str) -> tuple[BinaryIO, os.stat_result] | None:
    """A tail's file opened, never through a link, with its stat; None when there is none."""
    opened = open_listed(folder / name)
    if opened is None:
        return None
    return opened[0], os.fstat(opened[0].fileno())


def whole_lines(data: bytes) -> tuple[list[str], int]:
    """The whole lines of a chunk (a last one without its newline is not whole yet) and the bytes
    they take."""
    end = data.rfind(b"\n") + 1
    return [line.decode("utf-8", "replace") for line in data[:end].split(b"\n")[:-1]], end


def live_tail(folder: Path | None, instance: str, most: int = LATEST_LINES) -> tuple[tuple[Line, ...], Position] | None:
    """The append-only tail's last lines (at most most, cleaned and redacted as lines_of) and the
    position after them; None without the file."""
    opened = None if folder is None else open_live(folder, live_name(instance))
    if opened is None:
        return None
    file, info = opened
    with file:
        start = max(0, info.st_size - LIVE_READ)
        file.seek(start)
        data = file.read(info.st_size - start)
    if start:
        # The first line may be cut: it begins after the first newline.
        cut = data.find(b"\n") + 1
        data, start = data[cut:], start + cut
    lines, used = whole_lines(data)
    return lines_of(lines, most, newest=True), Position(info.st_ino, start + used)


def live_since(
    folder: Path | None, instance: str, position: Position
) -> tuple[tuple[Line, ...], Position, bool] | None:
    """The lines the append-only tail gained after position (from the rotated file first, when it
    was rotated since), the position after them, and whether the reader must begin anew (the file
    is another, or more came than LIVE_READ or LATEST_LINES: then its last lines); None without the
    file."""
    if folder is None:
        return None
    name = live_name(instance)
    opened = open_live(folder, name)
    if opened is None:
        return None
    file, info = opened
    with file:
        chunks: list[bytes] = []
        if info.st_ino != position.inode:
            older = open_live(folder, name + ".1")
            if older is None or older[1].st_ino != position.inode or older[1].st_size < position.offset:
                if older is not None:
                    older[0].close()
                found = live_tail(folder, instance)
                return None if found is None else (found[0], found[1], True)
            with older[0]:
                older[0].seek(position.offset)
                chunks.append(older[0].read(LIVE_READ + 1))
            start = 0
        elif info.st_size < position.offset:
            found = live_tail(folder, instance)
            return None if found is None else (found[0], found[1], True)
        else:
            start = position.offset
        file.seek(start)
        chunks.append(file.read(LIVE_READ + 1))
    if sum(len(chunk) for chunk in chunks) > LIVE_READ:
        found = live_tail(folder, instance)
        return None if found is None else (found[0], found[1], True)
    older_lines: list[str] = []
    if len(chunks) == 2:
        # The rotated file's rest: its last line is whole (the host rotates between lines).
        older_lines = whole_lines(chunks[0] if chunks[0].endswith(b"\n") else chunks[0] + b"\n")[0]
    lines, used = whole_lines(chunks[-1])
    every = older_lines + lines
    # More than a page keeps: its newest lines, the reader told to begin anew (none is lost unseen).
    return lines_of(every, LATEST_LINES, newest=True), Position(info.st_ino, start + used), len(every) > LATEST_LINES
