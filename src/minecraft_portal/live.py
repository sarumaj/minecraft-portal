"""Live updates (MODE=live): the host's read-only folders watched with inotify, each change pushed at
once to the pages that show it, as Server-Sent Events (text/event-stream) on /live.

The browser never gets more here than the pages already show it: an event names what changed
(progress, usage, console) and the page asks the portal's own address for it again, with the same
checks as ever; the log's new lines come as the log page shows them (logs.py: the host's
append-only tail, cleaned and redacted again). The pages work without it: polling stays.

One Watcher per process: one thread reads the inotify descriptor (a ctypes call into the C
library, which Python links: glibc or musl) and counts each watched folder's changes; a folder it
cannot watch (not there yet, inotify not available, its watches used up) is looked at every
POLL_SECONDS instead (its entries' names, sizes, times and inodes), and watched once it can be.
Each stream waits on the watcher's condition for its folders' counts to move.
"""

from __future__ import annotations

import contextlib
import ctypes
import os
import select
import struct
import sys
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

# inotify's flags (linux/inotify.h).
IN_MODIFY = 0x2
IN_ATTRIB = 0x4
IN_CLOSE_WRITE = 0x8
IN_MOVED_FROM = 0x40
IN_MOVED_TO = 0x80
IN_CREATE = 0x100
IN_DELETE = 0x200
IN_DELETE_SELF = 0x400
IN_MOVE_SELF = 0x800
IN_Q_OVERFLOW = 0x4000
IN_IGNORED = 0x8000
IN_ONLYDIR = 0x01000000
IN_DONT_FOLLOW = 0x02000000
IN_NONBLOCK = 0o4000
IN_CLOEXEC = 0o2000000
MASK = (
    IN_MODIFY
    | IN_ATTRIB
    | IN_CLOSE_WRITE
    | IN_MOVED_FROM
    | IN_MOVED_TO
    | IN_CREATE
    | IN_DELETE
    | IN_DELETE_SELF
    | IN_MOVE_SELF
    | IN_ONLYDIR
    | IN_DONT_FOLLOW
)
EVENT = struct.Struct("iIII")
# How often a folder without a watch is looked at, and the most of its entries compared.
POLL_SECONDS = 1.0
ENTRIES_MAX = 4096


def inotify() -> tuple[Callable[[int, bytes, int], int], Callable[[int, int], int], int] | None:
    """inotify's add and remove calls and a new descriptor (non-blocking), None where there is none."""
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        init, add, remove = libc.inotify_init1, libc.inotify_add_watch, libc.inotify_rm_watch
    except OSError, AttributeError:
        return None
    init.argtypes, init.restype = [ctypes.c_int], ctypes.c_int
    add.argtypes, add.restype = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32], ctypes.c_int
    remove.argtypes, remove.restype = [ctypes.c_int, ctypes.c_int], ctypes.c_int
    handle = init(IN_NONBLOCK | IN_CLOEXEC)
    return None if handle < 0 else (add, remove, handle)


def signature(folder: Path) -> tuple[tuple[str, int, int, int], ...] | None:
    """What a folder holds as far as a change shows (each entry's name, inode, size and time), None
    when it cannot be read."""
    try:
        with os.scandir(folder) as entries:
            found: list[tuple[str, int, int, int]] = []
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                found.append((entry.name, info.st_ino, info.st_size, info.st_mtime_ns))
                if len(found) >= ENTRIES_MAX:
                    break
    except OSError:
        return None
    return tuple(sorted(found))


class Watcher:  # pylint: disable=too-many-instance-attributes  # its state, a field each
    """Each watched folder's count of changes, kept by one thread (started at the first watch)."""

    def __init__(self, use_inotify: bool = True) -> None:
        self.condition = threading.Condition()
        self.counts: dict[Path, int] = {}
        self.watches: dict[int, Path] = {}
        self.unwatched: dict[Path, tuple[tuple[str, int, int, int], ...] | None] = {}
        self.use_inotify = use_inotify
        self.calls: tuple[Callable[[int, bytes, int], int], Callable[[int, int], int], int] | None = None
        self.thread: threading.Thread | None = None
        self.next_look = 0.0

    def add(self, folders: Iterable[Path]) -> None:
        """The folders watched from now on (each once); the first call opens inotify and starts
        the thread."""
        with self.condition:
            new = [folder for folder in folders if folder not in self.counts]
        # A folder's look (many stats) outside the lock: the streams wait on it.
        looks = {folder: signature(folder) for folder in new}
        with self.condition:
            if self.thread is None and self.use_inotify:
                self.calls = inotify()
            for folder in new:
                if folder not in self.counts:
                    self.counts[folder] = 0
                    if not self.watch(folder):
                        self.unwatched[folder] = looks[folder]
            if self.thread is None:
                self.thread = threading.Thread(target=self.run, name="live-watch", daemon=True)
                self.thread.start()

    def watch(self, folder: Path) -> bool:
        """Whether inotify watches the folder now (the caller holds the condition)."""
        if self.calls is None:
            return False
        add, _, handle = self.calls
        number = add(handle, os.fsencode(folder), MASK)
        if number < 0:
            return False
        self.watches[number] = folder
        return True

    def snapshot(self, folders: Iterable[Path]) -> dict[Path, int]:
        """The folders' counts now."""
        with self.condition:
            return {folder: self.counts.get(folder, 0) for folder in folders}

    def wait(self, seen: dict[Path, int], seconds: float) -> set[Path]:
        """The folders of seen whose count moved since, waiting at most seconds for one to."""
        deadline = time.monotonic() + seconds
        with self.condition:
            while True:
                moved = {folder for folder, count in seen.items() if self.counts.get(folder, 0) != count}
                left = deadline - time.monotonic()
                if moved or left <= 0:
                    return moved
                self.condition.wait(left)

    def changed(self, folders: Iterable[Path]) -> None:
        """Counts a change of each folder and wakes the waiting streams (the caller holds the condition)."""
        for folder in folders:
            self.counts[folder] = self.counts.get(folder, 0) + 1
        self.condition.notify_all()

    def run(self) -> None:
        """The watcher's loop: inotify's events as they come, the unwatched folders every POLL_SECONDS."""
        while True:
            try:
                self.round()
            except Exception as error:  # pylint: disable=broad-exception-caught  # the loop goes on
                print(f"live: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
                time.sleep(POLL_SECONDS)

    def round(self) -> None:
        """One wait for inotify's events (until the next look), then, every POLL_SECONDS, a look at
        the unwatched folders (their signatures taken outside the lock)."""
        left = max(0.0, self.next_look - time.monotonic())
        if self.calls is not None:
            readable, _, _ = select.select([self.calls[2]], [], [], left)
            if readable:
                self.read_events()
        else:
            time.sleep(left)
        if time.monotonic() < self.next_look:
            return
        self.next_look = time.monotonic() + POLL_SECONDS
        with self.condition:
            folders = list(self.unwatched)
        looks = {folder: signature(folder) for folder in folders}
        with self.condition:
            moved: list[Path] = []
            for folder, now in looks.items():
                if folder not in self.unwatched:
                    continue
                if self.watch(folder):
                    del self.unwatched[folder]
                    moved.append(folder)
                elif now != self.unwatched[folder]:
                    self.unwatched[folder] = now
                    moved.append(folder)
            if moved:
                self.changed(moved)

    def read_events(self) -> None:
        """inotify's events read and counted: a folder gone loses its watch and is looked at instead;
        an overflow counts a change of every folder."""
        assert self.calls is not None
        _, remove, handle = self.calls
        try:
            data = os.read(handle, 65536)
        except BlockingIOError:
            return
        moved: set[Path] = set()
        with self.condition:
            at = 0
            while at + EVENT.size <= len(data):
                number, mask, _, length = EVENT.unpack_from(data, at)
                at += EVENT.size + length
                if mask & IN_Q_OVERFLOW:
                    moved |= set(self.counts)
                    continue
                folder = self.watches.get(number)
                if folder is None:
                    continue
                moved.add(folder)
                if mask & (IN_IGNORED | IN_DELETE_SELF | IN_MOVE_SELF):
                    del self.watches[number]
                    if not mask & IN_IGNORED:
                        with contextlib.suppress(OSError):
                            remove(handle, number)
                    self.unwatched[folder] = None
            if moved:
                self.changed(moved)


def event(name: str = "", data: str = "", event_id: str = "", retry: int = 0) -> bytes:
    """One Server-Sent Event (data on one line: the callers send JSON or nothing)."""
    lines: list[str] = []
    if retry:
        lines.append(f"retry: {retry}")
    if event_id:
        lines.append(f"id: {event_id}")
    if name:
        lines.append(f"event: {name}")
    lines.append(f"data: {data}")
    return ("\n".join(lines) + "\n\n").encode()


PING = b": ping\n\n"


class Stream:
    """A stream's body for the WSGI server: its events as they come; closed (the connection gone,
    the server stopping) it gives its slot back, once, whether it ever began or not."""

    def __init__(self, events: Iterator[bytes], release: Callable[[], None]) -> None:
        self.events = events
        self.release = release
        self.closed = False
        self.lock = threading.Lock()

    def __iter__(self) -> Iterator[bytes]:
        return self

    def __next__(self) -> bytes:
        if self.closed:
            raise StopIteration
        return next(self.events)

    def close(self) -> None:
        """The slot given back (once, also when two threads close it), the events' generator closed
        (one still running in another thread ends at its next event: closed is seen there)."""
        with self.lock:
            if self.closed:
                return
            self.closed = True
        with contextlib.suppress(Exception):
            close = getattr(self.events, "close", None)
            if close is not None:
                close()
        self.release()


class Slots:
    """The streams held at once: at most most in all, at most each for a person."""

    def __init__(self, most: int, each: int) -> None:
        self.most, self.each = most, each
        self.held: dict[str, int] = {}
        self.lock = threading.Lock()

    def take(self, person: str) -> str:
        """ "" when a slot is taken for the person, else why not: busy (all held) or person (theirs)."""
        with self.lock:
            if sum(self.held.values()) >= self.most:
                return "busy"
            if self.held.get(person, 0) >= self.each:
                return "person"
            self.held[person] = self.held.get(person, 0) + 1
            return ""

    def give_back(self, person: str) -> None:
        """A slot of the person's given back."""
        with self.lock:
            left = self.held.get(person, 0) - 1
            if left > 0:
                self.held[person] = left
            else:
                self.held.pop(person, None)
